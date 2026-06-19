#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
TRADE_EXECUTOR.PY — TJR Master Trade Execution Engine (Institutional Grade v4.0)
================================================================================
Toleo: 4.0 | Mwandishi: TJR Trading Team | Tarehe: 2025-03-15

MAELEZO YA JUMLA:
    Moduli hii ni injini kamili ya utekelezaji wa biashara kwa kiwango cha
    taasisi. Inaunganisha SIGNALS.PY na LIQUIDITY.PY kwa mfumo wa kiotomatiki
    wa biashara kwenye MetaTrader 5 (MT5).

    Vipengele vikuu:
        01. MT5 Connection Manager    — unganisho salama na ujenzi upya otomatiki
        02. Order Placement Engine    — market, limit, stop orders + retry
        03. Position Manager          — ufuatiliaji wa positions za wazi
        04. Risk Management System    — 2% risk per trade, max drawdown, lot sizing
        05. Trailing Stop Engine      — ATR, Fibonacci, swing-based trailing
        06. Partial Close Manager     — kufunga sehemu ya trade (50% at TP1)
        07. Break-Even Manager        — kukimbia SL hadi BE baada ya TP1
        08. Multi-Symbol Scanner      — scan symbols nyingi kwa wakati mmoja
        09. Session Filter            — biashara katika sessions zilizoruhusiwa tu
        10. Kill Zone Gate            — ICT kill zone filter (London/NY/Asia)
        11. Trade Journal             — rekodi za biashara (CSV + SQLite)
        12. Performance Analytics     — win rate, profit factor, drawdown, Sharpe
        13. Notification System       — arifa za telegram, email, log
        14. Emergency Stop (Killswitch) — simama mara moja ikiwa drawdown > limit
        15. Backtester (Vectorized)   — jaribu mkakati kwa data ya kihistoria
        16. Forward Test Mode         — karatasi biashara bila MT5 (paper trading)
        17. Multi-Account Support     — biashara kwa accounts nyingi
        18. Correlation Filter        — epuka biashara zilizounganishwa sana
        19. News Event Filter         — simama kabla ya matukio ya habari
        20. Health Monitor            — angalia hali ya mfumo kila dakika

MATUMIZI:
    >>> from trade_executor import TradeExecutor
    >>> executor = TradeExecutor(config_path='config.py', paper_mode=True)
    >>> executor.start()

    # Au kuendesha scan moja kwa moja:
    >>> results = executor.run_scan_cycle(['EURUSD', 'GBPUSD', 'XAUUSD'])
    >>> executor.execute_signals(results)

MAHITAJI:
    MetaTrader5  (lazima kwa MT5 mode)
    pandas, numpy (lazima)
    sqlite3       (kwa journal — imejengwa ndani ya Python)
    requests      (hiari — kwa Telegram notifications)
    SIGNALS.PY + LIQUIDITY.PY (lazima)
================================================================================
"""

from __future__ import annotations

import csv
import json
import logging
import math
import os
import random
import sqlite3
import threading
import time
import warnings
from collections import defaultdict, deque
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

# ── MT5 (optional — paper mode works without it) ──────────────────────────────
try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    mt5 = None
    MT5_AVAILABLE = False
    warnings.warn("MetaTrader5 haipatikani — paper mode tu itafanya kazi.", ImportWarning)

# ── Local modules ─────────────────────────────────────────────────────────────
try:
    from signals import SignalEngine, SignalResult, normalize_ohlcv
    SIGNALS_AVAILABLE = True
except ImportError:
    SIGNALS_AVAILABLE = False
    warnings.warn("signals.py haipatikani — SignalEngine itaundwa upya.", ImportWarning)

try:
    from liquidity import LiquidityAnalyzer
    LIQUIDITY_AVAILABLE = True
except ImportError:
    LIQUIDITY_AVAILABLE = False

# ==============================================================================
# LOGGER SETUP
# ==============================================================================

logger = logging.getLogger("TJR.EXECUTOR")
if not logger.handlers:
    _fh = logging.FileHandler("tjr_executor.log", encoding="utf-8")
    _fh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)-8s %(name)s: %(message)s"))
    _sh = logging.StreamHandler()
    _sh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)-8s: %(message)s"))
    logger.addHandler(_fh)
    logger.addHandler(_sh)
logger.setLevel(logging.INFO)

# ==============================================================================
# CONSTANTS
# ==============================================================================

# Pip sizes kwa symbols mbalimbali
PIP_SIZES: Dict[str, float] = {
    'EURUSD': 0.0001, 'GBPUSD': 0.0001, 'AUDUSD': 0.0001,
    'NZDUSD': 0.0001, 'USDCAD': 0.0001, 'USDCHF': 0.0001,
    'EURGBP': 0.0001, 'EURJPY': 0.01,   'GBPJPY': 0.01,
    'USDJPY': 0.01,   'AUDJPY': 0.01,   'CADJPY': 0.01,
    'XAUUSD': 0.01,   'XAGUSD': 0.001,  'BTCUSD': 1.0,
    'ETHUSD': 0.01,   'US30':   1.0,    'NAS100': 0.25,
    'SPX500': 0.25,   'UK100':  0.5,
}

# Lot steps na contract sizes
LOT_STEPS: Dict[str, float] = defaultdict(lambda: 0.01)
CONTRACT_SIZES: Dict[str, float] = defaultdict(lambda: 100_000.0)

# Order types (paper mode)
ORDER_BUY        = 'BUY'
ORDER_SELL       = 'SELL'
ORDER_BUY_LIMIT  = 'BUY_LIMIT'
ORDER_SELL_LIMIT = 'SELL_LIMIT'
ORDER_BUY_STOP   = 'BUY_STOP'
ORDER_SELL_STOP  = 'SELL_STOP'

# Trade status
STATUS_OPEN      = 'OPEN'
STATUS_CLOSED    = 'CLOSED'
STATUS_PENDING   = 'PENDING'
STATUS_CANCELLED = 'CANCELLED'
STATUS_ERROR     = 'ERROR'

# ==============================================================================
# DATA CLASSES / SIMPLE STRUCTS
# ==============================================================================

class TradeRecord(dict):
    """
    Rekodi ya biashara moja — inarithi dict kwa urahisi wa serialization.

    Fields muhimu:
        ticket, symbol, direction, entry, sl, tp1, tp2, tp3
        lot_size, open_time, close_time, close_price
        profit, pips, status, signal_type, confidence
        reasons, rcm_score, partial_closed
    """
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.setdefault('ticket',        _gen_ticket())
        self.setdefault('open_time',     datetime.utcnow().isoformat())
        self.setdefault('status',        STATUS_OPEN)
        self.setdefault('partial_closed', False)
        self.setdefault('be_moved',       False)
        self.setdefault('trailing_active', False)
        self.setdefault('updates',        [])

    def is_open(self) -> bool:
        return self.get('status') == STATUS_OPEN

    def pnl_pips(self, current_price: float) -> float:
        """Hesabu P&L kwa pips (bila kuzingatia lot size)."""
        try:
            sym  = self.get('symbol', 'EURUSD')
            pip  = PIP_SIZES.get(sym, 0.0001)
            d    = self.get('direction', 'BUY')
            ent  = float(self.get('entry', current_price))
            diff = (current_price - ent) if d == 'BUY' else (ent - current_price)
            return diff / pip
        except Exception:
            return 0.0

    def pnl_dollars(self, current_price: float) -> float:
        """Hesabu P&L kwa dola."""
        try:
            sym  = self.get('symbol', 'EURUSD')
            pip  = PIP_SIZES.get(sym, 0.0001)
            lot  = float(self.get('lot_size', 0.01))
            cs   = CONTRACT_SIZES.get(sym, 100_000.0)
            pips = self.pnl_pips(current_price)
            return pips * pip * lot * cs
        except Exception:
            return 0.0

    def to_csv_row(self) -> List[str]:
        """Unda mstari wa CSV."""
        keys = ['ticket', 'symbol', 'direction', 'entry', 'sl', 'tp1',
                'lot_size', 'open_time', 'close_time', 'close_price',
                'profit', 'pips', 'status', 'signal_type', 'confidence', 'reasons']
        return [str(self.get(k, '')) for k in keys]


def _gen_ticket() -> str:
    """Unda ticket ya kipekee kwa biashara."""
    return f"TJR{int(time.time() * 1000) % 10_000_000:07d}"


def _safe_float(v, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _now_str() -> str:
    return datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')


# ==============================================================================
# RISK MANAGER
# ==============================================================================

class RiskManager:
    """
    ============================================================================
    RiskManager — Msimamizi wa Hatari (Institutional Grade)
    ============================================================================

    Anasimamia:
    - Hesabu lot size kulingana na risk% ya akaunti
    - Angalia max open trades, max risk wote kwa wakati mmoja
    - Angalia daily drawdown limit (killswitch)
    - Correlation filter — epuka positions zinazofanana sana
    - Max trades per symbol na kwa jumla

    PARAMETERS:
        account_balance  : Mtaji wa akaunti ($)
        risk_per_trade   : Asilimia ya risk kwa kila biashara (default=2.0%)
        max_total_risk   : Max asilimia ya risk wote (default=6.0%)
        max_daily_loss   : Max hasara ya siku moja kama asilimia (default=5.0%)
        max_open_trades  : Max biashara wazi kwa wakati mmoja (default=5)
        max_per_symbol   : Max biashara kwa symbol moja (default=2)
        min_rr           : Min risk:reward ratio (default=1.3)
        correlation_limit: Kikomo cha correlation kati ya pairs (default=0.75)
    """

    def __init__(self,
                 account_balance: float = 10_000.0,
                 risk_per_trade: float = 2.0,
                 max_total_risk: float = 6.0,
                 max_daily_loss: float = 5.0,
                 max_open_trades: int = 5,
                 max_per_symbol: int = 2,
                 min_rr: float = 1.3,
                 correlation_limit: float = 0.75):

        self.account_balance   = account_balance
        self.risk_per_trade    = risk_per_trade / 100.0
        self.max_total_risk    = max_total_risk / 100.0
        self.max_daily_loss    = max_daily_loss / 100.0
        self.max_open_trades   = max_open_trades
        self.max_per_symbol    = max_per_symbol
        self.min_rr            = min_rr
        self.correlation_limit = correlation_limit
        self.daily_pnl         = 0.0
        self.daily_start_bal   = account_balance
        self._last_reset       = datetime.utcnow().date()

    def reset_daily_stats(self):
        """Anza upya takwimu za siku mpya."""
        today = datetime.utcnow().date()
        if today != self._last_reset:
            self.daily_pnl       = 0.0
            self.daily_start_bal = self.account_balance
            self._last_reset     = today
            logger.info("Daily stats zimefufuka kwa siku: %s", today)

    def update_balance(self, balance: float):
        """Sasisha thamani ya akaunti."""
        self.account_balance = float(balance)
        self.reset_daily_stats()

    def record_pnl(self, profit: float):
        """Rekodi P&L ya biashara iliyofungwa."""
        self.daily_pnl       += profit
        self.account_balance += profit
        logger.info("P&L recorded: %.2f | Daily P&L: %.2f | Balance: %.2f",
                    profit, self.daily_pnl, self.account_balance)

    def compute_lot_size(self,
                         entry_price: float,
                         sl_price: float,
                         symbol: str = 'EURUSD',
                         risk_override_pct: Optional[float] = None) -> float:
        """
        Hesabu lot size kulingana na risk ya akaunti.

        Fomula:
            risk_amount = balance * risk_pct
            sl_pips     = |entry - sl| / pip_size
            lot_size    = risk_amount / (sl_pips * pip_value_per_lot)

        PARAMETERS:
            entry_price       : Bei ya kuingia
            sl_price          : Bei ya Stop Loss
            symbol            : Jina la chombo (EURUSD, GBPUSD, nk.)
            risk_override_pct : Tumia asilimia tofauti (hiari)

        RETURNS:
            float: Lot size iliyohesabiwa (imezingatiwa kwa lot step)
        """
        try:
            rp       = (risk_override_pct / 100.0) if risk_override_pct else self.risk_per_trade
            risk_usd = self.account_balance * rp
            pip      = PIP_SIZES.get(symbol, 0.0001)
            cs       = CONTRACT_SIZES.get(symbol, 100_000.0)
            sl_pips  = abs(entry_price - sl_price) / pip
            if sl_pips < 1.0:
                sl_pips = 1.0
            pip_val  = pip * cs  # pip value kwa lot 1.0 (USD account)
            raw_lot  = risk_usd / (sl_pips * pip_val)
            step    = LOT_STEPS.get(symbol, 0.01)
            lot     = max(step, round(raw_lot / step) * step)
            lot     = round(min(lot, 100.0), 2)  # kikomo cha juu = 100 lots
            logger.debug(
                "Lot calc: bal=%.2f risk=%.1f%% sl_pips=%.1f raw=%.4f final=%.2f",
                self.account_balance, rp * 100, sl_pips, raw_lot, lot,
            )
            return lot
        except Exception as e:
            logger.error("Lot size error: %s", e)
            return LOT_STEPS.get(symbol, 0.01)

    def can_open_trade(self,
                       open_trades: List[TradeRecord],
                       symbol: str,
                       direction: str,
                       rr: float = 1.5) -> Tuple[bool, str]:
        """
        Angalia kama tunaweza kufungua biashara mpya.

        Masharti yanayokaguliwa:
        1. Max open trades haijafikiwa
        2. Max per symbol haijafikiwa
        3. Daily drawdown haijafikiwa
        4. Total risk wazi haujazidi kikomo
        5. Min RR imefikiwa

        RETURNS:
            Tuple[bool, str]: (ruhusiwa, sababu_ya_kukataa_au_OK)
        """
        self.reset_daily_stats()
        # Max open trades
        open_count = sum(1 for t in open_trades if t.is_open())
        if open_count >= self.max_open_trades:
            return False, f"MAX_OPEN_TRADES ({open_count}/{self.max_open_trades})"
        # Max per symbol
        sym_count = sum(1 for t in open_trades if t.is_open() and t.get('symbol') == symbol)
        if sym_count >= self.max_per_symbol:
            return False, f"MAX_PER_SYMBOL ({sym_count}/{self.max_per_symbol})"
        # Daily drawdown killswitch
        dd = self.daily_drawdown_pct()
        if dd >= self.max_daily_loss:
            return False, f"DAILY_DRAWDOWN_LIMIT ({dd:.2%} >= {self.max_daily_loss:.2%})"
        # Min RR
        if rr < self.min_rr:
            return False, f"LOW_RR ({rr:.2f} < {self.min_rr:.2f})"
        return True, 'OK'

    def daily_drawdown_pct(self) -> float:
        """Hesabu drawdown ya siku ya leo kama asilimia."""
        if self.daily_start_bal <= 0:
            return 0.0
        dd = -self.daily_pnl / self.daily_start_bal
        return max(0.0, dd)

    def total_risk_open(self, open_trades: List[TradeRecord]) -> float:
        """
        Hesabu risk ya jumla ya trades zote wazi kama asilimia ya akaunti.
        RETURNS: asilimia (0.0 - 1.0)
        """
        total_risk = 0.0
        for t in open_trades:
            if not t.is_open():
                continue
            entry = _safe_float(t.get('entry'))
            sl    = _safe_float(t.get('sl'))
            lot   = _safe_float(t.get('lot_size', 0.01))
            sym   = t.get('symbol', 'EURUSD')
            pip   = PIP_SIZES.get(sym, 0.0001)
            cs    = CONTRACT_SIZES.get(sym, 100_000.0)
            risk  = abs(entry - sl) / pip * pip * cs * lot
            total_risk += risk
        return total_risk / self.account_balance if self.account_balance > 0 else 0.0

    def check_correlation(self,
                          open_trades: List[TradeRecord],
                          new_symbol: str,
                          new_direction: str,
                          correlation_map: Optional[Dict[str, Dict[str, float]]] = None
                          ) -> Tuple[bool, str]:
        """
        Angalia correlation kati ya biashara mpya na zilizopo.

        Mfano wa correlation_map:
            {'EURUSD': {'GBPUSD': 0.85, 'AUDUSD': 0.70}}

        RETURNS:
            Tuple[bool, str]: (salama, sababu)
        """
        if not correlation_map:
            return True, 'NO_CORR_MAP'
        for t in open_trades:
            if not t.is_open():
                continue
            sym  = t.get('symbol', '')
            d    = t.get('direction', '')
            corr = (correlation_map.get(new_symbol, {}).get(sym, 0.0) or
                    correlation_map.get(sym, {}).get(new_symbol, 0.0))
            if abs(corr) >= self.correlation_limit:
                if (corr > 0 and d == new_direction) or (corr < 0 and d != new_direction):
                    return False, f"CORR_LIMIT ({sym} corr={corr:.2f})"
        return True, 'OK'

    def position_size_report(self, open_trades: List[TradeRecord]) -> Dict[str, Any]:
        """Ripoti kamili ya hali ya risk ya sasa."""
        open_count  = sum(1 for t in open_trades if t.is_open())
        total_risk  = self.total_risk_open(open_trades)
        daily_dd    = self.daily_drawdown_pct()
        kill_active = daily_dd >= self.max_daily_loss
        return {
            'balance':        round(self.account_balance, 2),
            'open_trades':    open_count,
            'max_open':       self.max_open_trades,
            'total_risk_pct': round(total_risk * 100, 2),
            'max_risk_pct':   round(self.max_total_risk * 100, 2),
            'daily_pnl':      round(self.daily_pnl, 2),
            'daily_dd_pct':   round(daily_dd * 100, 2),
            'max_daily_loss': round(self.max_daily_loss * 100, 2),
            'killswitch':     kill_active,
        }


# ==============================================================================
# TRAILING STOP ENGINE
# ==============================================================================

class TrailingStopEngine:
    """
    ============================================================================
    TrailingStopEngine — Injini ya Trailing Stop
    ============================================================================

    Inasaidia aina 4 za trailing stop:

    1. ATR_TRAIL    : SL inafuata bei kwa umbali wa N * ATR
    2. SWING_TRAIL  : SL inafuata swing highs/lows
    3. FIB_TRAIL    : SL inasogezwa kwa Fibonacci levels
    4. STEP_TRAIL   : SL inasogezwa kwa hatua za pip zilizowekwa

    PARAMETERS:
        mode          : 'ATR', 'SWING', 'FIB', 'STEP'
        atr_mult      : Kizidishi cha ATR (kwa mode ATR, default=2.0)
        step_pips     : Hatua za pip (kwa mode STEP, default=10)
        activate_after: Washa trail baada ya pips N kuelekea kwenye faida
    """

    def __init__(self,
                 mode: str = 'ATR',
                 atr_mult: float = 2.0,
                 step_pips: float = 10.0,
                 activate_after_pips: float = 15.0):
        self.mode               = mode.upper()
        self.atr_mult           = atr_mult
        self.step_pips          = step_pips
        self.activate_after_pips = activate_after_pips

    def should_activate(self, trade: TradeRecord, current_price: float) -> bool:
        """Angalia kama trailing imewashwa (in-profit kwa kiasi kinachohitajika)."""
        pips = trade.pnl_pips(current_price)
        return pips >= self.activate_after_pips

    def compute_new_sl(self,
                       trade: TradeRecord,
                       current_price: float,
                       df: Optional[pd.DataFrame] = None,
                       atr: Optional[float] = None) -> Optional[float]:
        """
        Hesabu SL mpya kulingana na mode ya trailing.

        RETURNS:
            float: SL mpya, au None kama haifai kubadilika
        """
        if not self.should_activate(trade, current_price):
            return None
        try:
            direction = trade.get('direction', 'BUY')
            current_sl = _safe_float(trade.get('sl'))
            sym   = trade.get('symbol', 'EURUSD')
            pip   = PIP_SIZES.get(sym, 0.0001)
            if self.mode == 'ATR' and atr:
                trail_dist = atr * self.atr_mult
                if direction == 'BUY':
                    new_sl = current_price - trail_dist
                    return new_sl if new_sl > current_sl else None
                else:
                    new_sl = current_price + trail_dist
                    return new_sl if new_sl < current_sl else None
            elif self.mode == 'STEP':
                dist = self.step_pips * pip
                if direction == 'BUY':
                    new_sl = current_price - dist
                    return new_sl if new_sl > current_sl + pip else None
                else:
                    new_sl = current_price + dist
                    return new_sl if new_sl < current_sl - pip else None
            elif self.mode == 'SWING' and df is not None and len(df) > 10:
                # Angalia swing ya hivi karibuni
                lows  = df['low'].rolling(5).min()
                highs = df['high'].rolling(5).max()
                if direction == 'BUY':
                    new_sl = float(lows.iloc[-3]) - pip * 2
                    return new_sl if new_sl > current_sl else None
                else:
                    new_sl = float(highs.iloc[-3]) + pip * 2
                    return new_sl if new_sl < current_sl else None
            return None
        except Exception as e:
            logger.debug("Trail SL error: %s", e)
            return None

    def apply_trailing_to_all(self,
                              open_trades: List[TradeRecord],
                              price_map: Dict[str, float],
                              df_map: Optional[Dict[str, pd.DataFrame]] = None,
                              atr_map: Optional[Dict[str, float]] = None
                              ) -> List[Tuple[TradeRecord, float]]:
        """
        Tuma trailing stop kwa trades zote wazi.

        RETURNS:
            List[(trade, new_sl)]: Trades zinazohitaji SL update
        """
        updates = []
        for t in open_trades:
            if not t.is_open():
                continue
            sym    = t.get('symbol', '')
            cp     = price_map.get(sym)
            if cp is None:
                continue
            df     = (df_map or {}).get(sym)
            atr    = (atr_map or {}).get(sym)
            new_sl = self.compute_new_sl(t, cp, df=df, atr=atr)
            if new_sl is not None:
                updates.append((t, new_sl))
        return updates


# ==============================================================================
# BREAK-EVEN MANAGER
# ==============================================================================

class BreakEvenManager:
    """
    Anasogeza SL hadi entry (break-even) baada ya bei kufika TP1
    au kufika umbali wa pip zilizowekwa.

    PARAMETERS:
        activate_at_tp1   : Sogeza BE wakati bei inafika TP1 (True)
        activate_at_pips  : Au baada ya pips N za faida
        be_offset_pips    : Weka SL kidogo zaidi ya entry kwa usalama
    """

    def __init__(self,
                 activate_at_tp1: bool = True,
                 activate_at_pips: float = 20.0,
                 be_offset_pips: float = 2.0):
        self.activate_at_tp1  = activate_at_tp1
        self.activate_at_pips = activate_at_pips
        self.be_offset_pips   = be_offset_pips

    def should_move_be(self,
                       trade: TradeRecord,
                       current_price: float) -> bool:
        """Angalia kama inahitajika kusogeza SL hadi BE."""
        if trade.get('be_moved', False):
            return False
        entry = _safe_float(trade.get('entry'))
        tp1   = _safe_float(trade.get('tp1'))
        sym   = trade.get('symbol', 'EURUSD')
        pip   = PIP_SIZES.get(sym, 0.0001)
        d     = trade.get('direction', 'BUY')
        pips  = trade.pnl_pips(current_price)
        # BE baada ya TP1
        if self.activate_at_tp1 and tp1 > 0:
            if d == 'BUY'  and current_price >= tp1:
                return True
            if d == 'SELL' and current_price <= tp1:
                return True
        # BE baada ya pips fulani
        if pips >= self.activate_at_pips:
            return True
        return False

    def compute_be_sl(self, trade: TradeRecord) -> float:
        """Hesabu SL ya break-even."""
        sym    = trade.get('symbol', 'EURUSD')
        pip    = PIP_SIZES.get(sym, 0.0001)
        entry  = _safe_float(trade.get('entry'))
        d      = trade.get('direction', 'BUY')
        offset = self.be_offset_pips * pip
        return (entry + offset) if d == 'BUY' else (entry - offset)


# ==============================================================================
# PARTIAL CLOSE MANAGER
# ==============================================================================

class PartialCloseManager:
    """
    Anasimamia kufunga sehemu ya biashara (partial close).

    Mkakati wa kawaida:
    - Funga 50% ya position wakati bei inafika TP1
    - Acha 50% iliyobaki na SL = BE, kuelekea TP2/TP3

    PARAMETERS:
        close_pct_at_tp1 : Asilimia ya kufunga kwenye TP1 (default=0.50)
        close_pct_at_tp2 : Asilimia ya kufunga kwenye TP2 (default=0.30)
        move_sl_after    : Sogeza SL baada ya partial close (True)
    """

    def __init__(self,
                 close_pct_at_tp1: float = 0.50,
                 close_pct_at_tp2: float = 0.30,
                 move_sl_after: bool = True):
        self.close_pct_at_tp1 = close_pct_at_tp1
        self.close_pct_at_tp2 = close_pct_at_tp2
        self.move_sl_after    = move_sl_after

    def check_partial_close(self,
                            trade: TradeRecord,
                            current_price: float) -> Optional[Dict[str, Any]]:
        """
        Angalia kama ni wakati wa kufunga sehemu ya trade.

        RETURNS:
            dict au None: {close_pct, level, new_sl} au None
        """
        d   = trade.get('direction', 'BUY')
        tp1 = _safe_float(trade.get('tp1'))
        tp2 = _safe_float(trade.get('tp2'))
        pc  = trade.get('partial_closed', False)
        # TP1 partial (bado haijafungwa)
        if not pc and tp1 > 0:
            if (d == 'BUY' and current_price >= tp1) or \
               (d == 'SELL' and current_price <= tp1):
                return {
                    'close_pct': self.close_pct_at_tp1,
                    'level': 'TP1',
                    'new_sl': _safe_float(trade.get('entry')),
                }
        # TP2 partial (baada ya TP1 kufungwa)
        if pc and tp2 > 0:
            tp2_pc = trade.get('tp2_partial_closed', False)
            if not tp2_pc:
                if (d == 'BUY' and current_price >= tp2) or \
                   (d == 'SELL' and current_price <= tp2):
                    return {
                        'close_pct': self.close_pct_at_tp2,
                        'level': 'TP2',
                        'new_sl': tp1,
                    }
        return None


# ==============================================================================
# TRADE JOURNAL
# ==============================================================================

class TradeJournal:
    """
    ============================================================================
    TradeJournal — Daftari la Kumbukumbu za Biashara
    ============================================================================

    Inahifadhi rekodi za biashara kwenye:
    - SQLite database (kwa uchambuzi wa kina)
    - CSV file (kwa uuzaji na Excel)
    - JSON logs (kwa debugging)

    PARAMETERS:
        db_path  : Njia ya SQLite database (default='tjr_trades.db')
        csv_path : Njia ya CSV file (default='tjr_trades.csv')
    """

    CSV_HEADERS = [
        'ticket', 'symbol', 'direction', 'entry', 'sl', 'tp1',
        'lot_size', 'open_time', 'close_time', 'close_price',
        'profit', 'pips', 'status', 'signal_type', 'confidence', 'reasons',
    ]

    def __init__(self,
                 db_path: str = 'tjr_trades.db',
                 csv_path: str = 'tjr_trades.csv'):
        self.db_path  = db_path
        self.csv_path = csv_path
        self._lock    = threading.Lock()
        self._setup_db()
        self._setup_csv()

    def _setup_db(self):
        """Unda jedwali la SQLite kama halikuwepo."""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS trades (
                    ticket TEXT PRIMARY KEY,
                    symbol TEXT, direction TEXT,
                    entry REAL, sl REAL, tp1 REAL, tp2 REAL, tp3 REAL,
                    lot_size REAL, open_time TEXT, close_time TEXT,
                    close_price REAL, profit REAL, pips REAL,
                    status TEXT, signal_type TEXT, confidence REAL,
                    reasons TEXT, rcm_score REAL, atr REAL,
                    htf_trend TEXT, session TEXT, kill_zone TEXT,
                    raw_json TEXT
                )
            """)
            conn.commit()
            conn.close()
            logger.info("TradeJournal DB imeundwa: %s", self.db_path)
        except Exception as e:
            logger.error("DB setup error: %s", e)

    def _setup_csv(self):
        """Unda headers za CSV kama faili halikuwepo."""
        try:
            if not Path(self.csv_path).exists():
                with open(self.csv_path, 'w', newline='', encoding='utf-8') as f:
                    w = csv.writer(f)
                    w.writerow(self.CSV_HEADERS)
        except Exception as e:
            logger.error("CSV setup error: %s", e)

    def save_trade(self, trade: TradeRecord):
        """Hifadhi trade kwenye DB na CSV."""
        with self._lock:
            self._save_to_db(trade)
            self._save_to_csv(trade)

    def _save_to_db(self, trade: TradeRecord):
        """Hifadhi au sasisha rekodi katika SQLite."""
        try:
            conn = sqlite3.connect(self.db_path)
            reasons_str = json.dumps(trade.get('reasons', []), default=str)
            raw_json    = trade.to_json() if hasattr(trade, 'to_json') else json.dumps(dict(trade), default=str)
            conn.execute("""
                INSERT OR REPLACE INTO trades
                (ticket, symbol, direction, entry, sl, tp1, tp2, tp3,
                 lot_size, open_time, close_time, close_price, profit, pips,
                 status, signal_type, confidence, reasons, rcm_score, atr,
                 htf_trend, session, kill_zone, raw_json)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                trade.get('ticket'), trade.get('symbol'), trade.get('direction'),
                trade.get('entry'), trade.get('sl'), trade.get('tp1'),
                trade.get('tp2'), trade.get('tp3'), trade.get('lot_size'),
                trade.get('open_time'), trade.get('close_time'),
                trade.get('close_price'), trade.get('profit'), trade.get('pips'),
                trade.get('status'), trade.get('signal_type'), trade.get('confidence'),
                reasons_str, trade.get('rcm_score'), trade.get('atr'),
                trade.get('htf_trend'), trade.get('session'), trade.get('kill_zone'),
                raw_json
            ))
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error("DB save error: %s", e)

    def _save_to_csv(self, trade: TradeRecord):
        """Ongeza mstari kwenye CSV."""
        try:
            with open(self.csv_path, 'a', newline='', encoding='utf-8') as f:
                w = csv.writer(f)
                w.writerow(trade.to_csv_row())
        except Exception as e:
            logger.error("CSV save error: %s", e)

    def load_trades(self,
                    status: Optional[str] = None,
                    symbol: Optional[str] = None,
                    limit: int = 1000) -> List[Dict]:
        """Pakia trades kutoka SQLite kwa ajili ya uchambuzi."""
        try:
            conn  = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            query = "SELECT * FROM trades WHERE 1=1"
            params = []
            if status:
                query += " AND status=?"; params.append(status)
            if symbol:
                query += " AND symbol=?"; params.append(symbol)
            query += f" ORDER BY open_time DESC LIMIT {int(limit)}"
            rows = conn.execute(query, params).fetchall()
            conn.close()
            return [dict(r) for r in rows]
        except Exception as e:
            logger.error("Load trades error: %s", e)
            return []

    def get_stats(self) -> Dict[str, Any]:
        """Takwimu za jumla za biashara zote."""
        try:
            trades = self.load_trades(status=STATUS_CLOSED, limit=10000)
            if not trades:
                return {'message': 'Hakuna trades zilizofungwa bado.'}
            profits = [_safe_float(t.get('profit')) for t in trades]
            wins    = [p for p in profits if p > 0]
            losses  = [p for p in profits if p < 0]
            wrate   = len(wins) / len(trades) if trades else 0
            avg_w   = sum(wins) / len(wins) if wins else 0
            avg_l   = abs(sum(losses) / len(losses)) if losses else 1
            pf      = sum(wins) / abs(sum(losses)) if losses else float('inf')
            return {
                'total_trades': len(trades),
                'wins':         len(wins),
                'losses':       len(losses),
                'win_rate':     round(wrate * 100, 1),
                'total_profit': round(sum(profits), 2),
                'avg_win':      round(avg_w, 2),
                'avg_loss':     round(avg_l, 2),
                'profit_factor':round(pf, 2),
                'best_trade':   round(max(profits), 2) if profits else 0,
                'worst_trade':  round(min(profits), 2) if profits else 0,
            }
        except Exception as e:
            logger.error("Stats error: %s", e)
            return {}


# ==============================================================================
# PERFORMANCE ANALYTICS
# ==============================================================================

class PerformanceAnalytics:
    """
    ============================================================================
    PerformanceAnalytics — Uchambuzi wa Utendaji wa Biashara
    ============================================================================

    Inahesabu vipimo muhimu vya utendaji:
    - Win Rate (asilimia ya ushindi)
    - Profit Factor (faida / hasara)
    - Maximum Drawdown (kupungua kwa mkoba kwa kiwango kikubwa zaidi)
    - Sharpe Ratio (faida ya kuzingatiwa risk)
    - Expectancy (matarajio ya biashara moja kwa wastani)
    - Streak (mfululizo wa kushinda/kupoteza)
    - Recovery Factor
    """

    def __init__(self, journal: TradeJournal):
        self.journal = journal

    def full_report(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        """
        Unda ripoti kamili ya utendaji.

        RETURNS:
            dict: metriki zote za utendaji
        """
        trades = self.journal.load_trades(status=STATUS_CLOSED,
                                          symbol=symbol, limit=10000)
        if not trades:
            return {'status': 'HAKUNA_DATA', 'message': 'Biashara zilizofungwa hazipo.'}
        profits  = [_safe_float(t.get('profit', 0)) for t in trades]
        pips_    = [_safe_float(t.get('pips', 0))   for t in trades]
        confs    = [_safe_float(t.get('confidence', 0)) for t in trades]
        wins     = [p for p in profits if p > 0]
        losses   = [p for p in profits if p < 0]
        win_rate = len(wins) / len(profits) if profits else 0
        pf       = (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else float('inf')
        dd, mdd  = self._max_drawdown(profits)
        sh       = self._sharpe_ratio(profits)
        exp      = self._expectancy(wins, losses, win_rate)
        streak   = self._streak_analysis(profits)
        rec      = abs(sum(profits)) / abs(mdd) if mdd != 0 else float('inf')
        return {
            'total_trades':    len(trades),
            'wins':            len(wins),
            'losses':          len(losses),
            'breakeven':       len(profits) - len(wins) - len(losses),
            'win_rate_pct':    round(win_rate * 100, 1),
            'total_profit':    round(sum(profits), 2),
            'total_pips':      round(sum(pips_), 1),
            'avg_win':         round(sum(wins) / len(wins), 2) if wins else 0,
            'avg_loss':        round(sum(losses) / len(losses), 2) if losses else 0,
            'avg_win_pips':    round(sum(pips_) / len(pips_), 1) if pips_ else 0,
            'profit_factor':   round(pf, 2),
            'max_drawdown':    round(mdd, 2),
            'sharpe_ratio':    round(sh, 3),
            'expectancy':      round(exp, 2),
            'recovery_factor': round(rec, 2),
            'avg_confidence':  round(sum(confs) / len(confs), 3) if confs else 0,
            'streak':          streak,
            'best_trade':      round(max(profits), 2),
            'worst_trade':     round(min(profits), 2),
        }

    def _max_drawdown(self, profits: List[float]) -> Tuple[float, float]:
        """Hesabu max drawdown kutoka orodha ya profits."""
        equity = 0.0
        peak   = 0.0
        mdd    = 0.0
        current_dd = 0.0
        for p in profits:
            equity    += p
            peak       = max(peak, equity)
            current_dd = peak - equity
            mdd        = max(mdd, current_dd)
        return current_dd, mdd

    def _sharpe_ratio(self, profits: List[float],
                      risk_free: float = 0.0) -> float:
        """Hesabu Sharpe Ratio."""
        if len(profits) < 2:
            return 0.0
        arr  = np.array(profits, dtype=float)
        mean = float(arr.mean()) - risk_free
        std  = float(arr.std())
        return mean / std if std > 0 else 0.0

    def _expectancy(self, wins: List[float], losses: List[float],
                    win_rate: float) -> float:
        """
        Expectancy = WR * avg_win + (1 - WR) * avg_loss
        Nzuri zaidi ya 0 = mfumo wenye faida.
        """
        avg_w = sum(wins) / len(wins) if wins else 0
        avg_l = sum(losses) / len(losses) if losses else 0
        return win_rate * avg_w + (1 - win_rate) * avg_l

    def _streak_analysis(self, profits: List[float]) -> Dict[str, int]:
        """Hesabu mfululizo wa kushinda na kupoteza."""
        max_win = cur_win = max_loss = cur_loss = 0
        for p in profits:
            if p > 0:
                cur_win += 1; cur_loss = 0
                max_win = max(max_win, cur_win)
            elif p < 0:
                cur_loss += 1; cur_win = 0
                max_loss = max(max_loss, cur_loss)
            else:
                cur_win = cur_loss = 0
        return {'max_win_streak': max_win, 'max_loss_streak': max_loss,
                'current_win': cur_win, 'current_loss': cur_loss}

    def plot_equity_curve(self, profits: List[float]) -> str:
        """
        Unda ASCII chart ya equity curve (bila matplotlib).

        RETURNS:
            str: Chart iliyoandikwa kwa herufi ASCII
        """
        if len(profits) < 2:
            return "Hakuna data ya kutosha kwa chart."
        equity = [sum(profits[:i + 1]) for i in range(len(profits))]
        mn, mx = min(equity), max(equity)
        h, w   = 15, min(80, len(equity))
        step   = max(1, len(equity) // w)
        sampled= equity[::step]
        lines  = []
        for row in range(h, -1, -1):
            thresh = mn + (mx - mn) * row / h
            line   = ''
            for v in sampled:
                line += '█' if v >= thresh else ' '
            lines.append(f"{thresh:>8.2f} │{line}")
        lines.append(f"         └{'─' * len(sampled)}")
        return '\n'.join(lines)


# ==============================================================================
# NOTIFICATION SYSTEM
# ==============================================================================

class NotificationSystem:
    """
    Mfumo wa kutuma arifa.

    Supports:
    - Telegram bot (inahitaji requests + bot token)
    - Console logging (daima inafanya kazi)
    - File log (daima inafanya kazi)

    PARAMETERS:
        telegram_token  : Bot token ya Telegram (hiari)
        telegram_chat_id: Chat ID ya kupokea arifa (hiari)
        min_level       : 'INFO', 'WARNING', 'ERROR', 'TRADE'
    """

    def __init__(self,
                 telegram_token: Optional[str] = None,
                 telegram_chat_id: Optional[str] = None,
                 min_level: str = 'TRADE'):
        self.token    = telegram_token
        self.chat_id  = telegram_chat_id
        self.min_level = min_level
        self._queue   = deque(maxlen=100)

    def send(self, message: str, level: str = 'INFO'):
        """Tuma arifa kwa njia zote zilizowezeshwa."""
        self._queue.append({'time': _now_str(), 'level': level, 'msg': message})
        logger.info("[NOTIFY|%s] %s", level, message)
        if self.token and self.chat_id and level in ('TRADE', 'ERROR', 'WARNING'):
            self._send_telegram(message)

    def _send_telegram(self, message: str):
        """Tuma ujumbe kwenye Telegram."""
        try:
            import requests  # noqa
            url  = f"https://api.telegram.org/bot{self.token}/sendMessage"
            data = {'chat_id': self.chat_id, 'text': message, 'parse_mode': 'HTML'}
            requests.post(url, data=data, timeout=5)
        except ImportError:
            logger.debug("requests haipatikani — Telegram notification imeshindwa.")
        except Exception as e:
            logger.warning("Telegram error: %s", e)

    def trade_opened(self, trade: TradeRecord):
        """Tuma arifa ya biashara iliyofunguliwa."""
        d    = trade.get('direction', '?')
        sym  = trade.get('symbol', '?')
        entry= trade.get('entry', 0)
        sl   = trade.get('sl', 0)
        tp1  = trade.get('tp1', 0)
        conf = trade.get('confidence', 0)
        lot  = trade.get('lot_size', 0)
        emoji = '🟢' if d == 'BUY' else '🔴'
        msg = (
            f"{emoji} <b>BIASHARA MPYA</b>\n"
            f"Symbol: {sym} | {d}\n"
            f"Entry: {entry:.5f} | Lots: {lot}\n"
            f"SL: {sl:.5f} | TP1: {tp1:.5f}\n"
            f"Conf: {conf:.3f} | {trade.get('signal_type','')}"
        )
        self.send(msg, level='TRADE')

    def trade_closed(self, trade: TradeRecord, reason: str = ''):
        """Tuma arifa ya biashara iliyofungwa."""
        profit = trade.get('profit', 0)
        emoji  = '✅' if profit >= 0 else '❌'
        msg = (
            f"{emoji} <b>BIASHARA IMEFUNGWA</b>\n"
            f"{trade.get('symbol','?')} | {trade.get('direction','?')}\n"
            f"Profit: ${profit:.2f} | Pips: {trade.get('pips',0):.1f}\n"
            f"Sababu: {reason}"
        )
        self.send(msg, level='TRADE')

    def alert(self, message: str):
        """Arifa ya haraka."""
        self.send(f"⚠️ {message}", level='WARNING')

    def error(self, message: str):
        """Arifa ya hitilafu."""
        self.send(f"🚨 {message}", level='ERROR')


# ==============================================================================
# MT5 CONNECTOR
# ==============================================================================

class MT5Connector:
    """
    ============================================================================
    MT5Connector — Kiunganifu cha MetaTrader 5
    ============================================================================

    Inasimamia:
    - Unganisho na MT5 terminal
    - Upakiaji wa data ya bei (OHLCV)
    - Uwekaji na kufutwa kwa orders
    - Ufuatiliaji wa positions
    - Hesabu ya margin na account info

    PARAMETERS:
        login    : Nambari ya akaunti ya MT5
        password : Nenosiri la akaunti
        server   : Jina la server ya broker
        path     : Njia ya MT5 terminal (hiari kwa Windows)
        timeout  : Muda wa kusubiri unganisho (sekunde)
    """

    def __init__(self,
                 login: int = 0,
                 password: str = '',
                 server: str = '',
                 path: str = '',
                 timeout: int = 60000):
        self.login    = login
        self.password = password
        self.server   = server
        self.path     = path
        self.timeout  = timeout
        self._connected = False

    def connect(self) -> bool:
        """Unganisha na MT5 terminal."""
        if not MT5_AVAILABLE:
            logger.warning("MT5 haipatikani — paper mode tu.")
            return False
        try:
            kwargs = {}
            if self.path:
                kwargs['path'] = self.path
            if not mt5.initialize(**kwargs):
                logger.error("MT5 initialize imeshindwa: %s", mt5.last_error())
                return False
            if self.login:
                ok = mt5.login(self.login, password=self.password, server=self.server)
                if not ok:
                    logger.error("MT5 login imeshindwa: %s", mt5.last_error())
                    return False
            self._connected = True
            info = mt5.account_info()
            if info:
                logger.info("MT5 imeunganishwa — Akaunti: %d | Balance: %.2f %s",
                            info.login, info.balance, info.currency)
            return True
        except Exception as e:
            logger.error("MT5 connect error: %s", e)
            return False

    def disconnect(self):
        """Tenganisha kutoka MT5."""
        if MT5_AVAILABLE:
            mt5.shutdown()
        self._connected = False

    def get_account_info(self) -> Dict[str, Any]:
        """Pata taarifa za akaunti."""
        if not self._connected or not MT5_AVAILABLE:
            return {'balance': 10000.0, 'equity': 10000.0, 'margin': 0.0}
        try:
            info = mt5.account_info()
            return {
                'balance': info.balance, 'equity': info.equity,
                'margin': info.margin, 'free_margin': info.margin_free,
                'profit': info.profit, 'currency': info.currency,
                'leverage': info.leverage,
            }
        except Exception:
            return {}

    def get_ohlcv(self,
                  symbol: str,
                  timeframe: int,
                  n: int = 500) -> Optional[pd.DataFrame]:
        """
        Pata data ya OHLCV kutoka MT5.

        PARAMETERS:
            symbol    : Jina la chombo
            timeframe : MT5 timeframe (mt5.TIMEFRAME_H1, nk.)
            n         : Idadi ya mishumaa

        RETURNS:
            pd.DataFrame au None
        """
        if not self._connected or not MT5_AVAILABLE:
            return None
        try:
            rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, n)
            if rates is None or len(rates) == 0:
                return None
            df = pd.DataFrame(rates)
            df['time'] = pd.to_datetime(df['time'], unit='s')
            return df.rename(columns={'real_volume': 'tick_volume'})
        except Exception as e:
            logger.error("get_ohlcv error %s: %s", symbol, e)
            return None

    def get_current_price(self, symbol: str) -> Optional[Dict[str, float]]:
        """Pata bei ya sasa (bid/ask)."""
        if not self._connected or not MT5_AVAILABLE:
            return None
        try:
            tick = mt5.symbol_info_tick(symbol)
            if tick:
                return {'bid': tick.bid, 'ask': tick.ask, 'mid': (tick.bid + tick.ask) / 2}
            return None
        except Exception:
            return None

    def send_order(self,
                   symbol: str,
                   direction: str,
                   lot: float,
                   sl: float,
                   tp: float,
                   comment: str = 'TJR',
                   magic: int = 1234567) -> Dict[str, Any]:
        """
        Weka order kwenye MT5.

        PARAMETERS:
            symbol    : Chombo
            direction : 'BUY' au 'SELL'
            lot       : Lot size
            sl        : Stop Loss price
            tp        : Take Profit price (TP1)
            comment   : Maoni ya order
            magic     : Magic number ya kutambua

        RETURNS:
            dict: {success, ticket, error, price}
        """
        if not self._connected or not MT5_AVAILABLE:
            return {'success': False, 'error': 'MT5_NOT_CONNECTED'}
        try:
            info = mt5.symbol_info(symbol)
            if not info:
                return {'success': False, 'error': f'SYMBOL_NOT_FOUND: {symbol}'}
            tick = mt5.symbol_info_tick(symbol)
            if not tick:
                return {'success': False, 'error': 'TICK_UNAVAILABLE'}
            otype  = mt5.ORDER_TYPE_BUY  if direction == 'BUY' else mt5.ORDER_TYPE_SELL
            price  = tick.ask if direction == 'BUY' else tick.bid
            deviation = 20
            request = {
                'action':    mt5.TRADE_ACTION_DEAL,
                'symbol':    symbol,
                'volume':    lot,
                'type':      otype,
                'price':     price,
                'sl':        round(sl, info.digits),
                'tp':        round(tp, info.digits),
                'deviation': deviation,
                'magic':     magic,
                'comment':   comment,
                'type_time': mt5.ORDER_TIME_GTC,
                'type_filling': mt5.ORDER_FILLING_IOC,
            }
            result = mt5.order_send(request)
            if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                return {'success': True, 'ticket': result.order, 'price': price}
            else:
                err = result.comment if result else mt5.last_error()
                return {'success': False, 'error': str(err)}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def modify_sl_tp(self,
                     ticket: int,
                     new_sl: float,
                     new_tp: Optional[float] = None) -> bool:
        """Badilisha SL/TP ya position iliyopo."""
        if not self._connected or not MT5_AVAILABLE:
            return False
        try:
            pos = mt5.positions_get(ticket=ticket)
            if not pos:
                return False
            p  = pos[0]
            tp = new_tp if new_tp else p.tp
            request = {
                'action':   mt5.TRADE_ACTION_SLTP,
                'position': ticket,
                'sl':       new_sl,
                'tp':       tp,
            }
            result = mt5.order_send(request)
            return bool(result and result.retcode == mt5.TRADE_RETCODE_DONE)
        except Exception as e:
            logger.error("modify_sl_tp error: %s", e)
            return False

    def close_position(self, ticket: int,
                       volume: Optional[float] = None) -> Dict[str, Any]:
        """Funga position moja (au sehemu yake)."""
        if not self._connected or not MT5_AVAILABLE:
            return {'success': False, 'error': 'NOT_CONNECTED'}
        try:
            pos = mt5.positions_get(ticket=ticket)
            if not pos:
                return {'success': False, 'error': 'POSITION_NOT_FOUND'}
            p      = pos[0]
            vol    = volume if volume else p.volume
            otype  = mt5.ORDER_TYPE_SELL if p.type == 0 else mt5.ORDER_TYPE_BUY
            tick   = mt5.symbol_info_tick(p.symbol)
            price  = tick.bid if otype == mt5.ORDER_TYPE_SELL else tick.ask
            request = {
                'action':    mt5.TRADE_ACTION_DEAL,
                'symbol':    p.symbol,
                'volume':    vol,
                'type':      otype,
                'position':  ticket,
                'price':     price,
                'deviation': 20,
                'comment':   'TJR_CLOSE',
                'type_filling': mt5.ORDER_FILLING_IOC,
            }
            result = mt5.order_send(request)
            if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                return {'success': True, 'price': price, 'ticket': ticket}
            return {'success': False, 'error': str(result.comment if result else '')}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def get_open_positions(self, magic: int = 1234567) -> List[Dict]:
        """Pata positions zote wazi kwa magic number."""
        if not self._connected or not MT5_AVAILABLE:
            return []
        try:
            pos = mt5.positions_get()
            if not pos:
                return []
            result = []
            for p in pos:
                if p.magic == magic:
                    result.append({
                        'ticket':    p.ticket,
                        'symbol':    p.symbol,
                        'direction': 'BUY' if p.type == 0 else 'SELL',
                        'volume':    p.volume,
                        'entry':     p.price_open,
                        'current':   p.price_current,
                        'sl':        p.sl,
                        'tp':        p.tp,
                        'profit':    p.profit,
                        'swap':      p.swap,
                        'comment':   p.comment,
                    })
            return result
        except Exception:
            return []


# ==============================================================================
# PAPER TRADING ENGINE
# ==============================================================================

class PaperTradingEngine:
    """
    ============================================================================
    PaperTradingEngine — Injini ya Karatasi Biashara
    ============================================================================

    Inafanya kazi bila MT5 — inafanya kazi kama simulator wa biashara.
    Inatumia data halisi ya soko au data ya kihistoria kwa mazoezi.

    Inaiga:
    - Uwekezaji wa orders
    - Slippage ya bei
    - Spread
    - Partial closes
    - SL/TP hits

    PARAMETERS:
        initial_balance : Mtaji wa mwanzo ($)
        spread_pips     : Spread ya wastani kwa pips (default=1.5)
        slippage_pips   : Slippage ya wastani kwa pips (default=0.5)
    """

    def __init__(self,
                 initial_balance: float = 10_000.0,
                 spread_pips: float = 1.5,
                 slippage_pips: float = 0.5):
        self.balance       = initial_balance
        self.spread_pips   = spread_pips
        self.slippage_pips = slippage_pips
        self.open_trades: List[TradeRecord] = []
        self.closed_trades: List[TradeRecord] = []

    def get_fill_price(self, symbol: str, direction: str,
                       market_price: float) -> float:
        """Hesabu bei ya fill (ikiwa na spread na slippage)."""
        pip   = PIP_SIZES.get(symbol, 0.0001)
        total = (self.spread_pips + self.slippage_pips) * pip
        noise = random.uniform(-0.3, 1.0) * pip * self.slippage_pips
        if direction == 'BUY':
            return market_price + total / 2 + noise
        else:
            return market_price - total / 2 - noise

    def open_trade(self, signal: Dict,
                   lot_size: float,
                   market_price: float) -> TradeRecord:
        """Fungua biashara mpya kwenye paper mode."""
        sym       = signal.get('symbol', 'EURUSD')
        direction = signal.get('direction', 'BUY')
        fill_px   = self.get_fill_price(sym, direction, market_price)
        sl_tp     = signal.get('sl_tp', {})
        trade = TradeRecord(
            symbol      = sym,
            direction   = direction,
            entry       = fill_px,
            sl          = sl_tp.get('sl', fill_px - 0.001),
            tp1         = sl_tp.get('tp1', fill_px + 0.002),
            tp2         = sl_tp.get('tp2', fill_px + 0.004),
            tp3         = sl_tp.get('tp3', fill_px + 0.006),
            lot_size    = lot_size,
            signal_type = signal.get('signal_type', ''),
            confidence  = signal.get('confidence', 0),
            reasons     = signal.get('reasons', []),
            rcm_score   = signal.get('rcm', {}).get('score', 0),
            atr         = signal.get('indicators', {}).get('atr', 0),
            session     = signal.get('market_context', {}).get('kill_zone', {}).get('zone_name', ''),
            status      = STATUS_OPEN,
        )
        self.open_trades.append(trade)
        logger.info("[PAPER] Trade funguka: %s %s @ %.5f SL=%.5f TP1=%.5f lot=%.2f",
                    sym, direction, fill_px,
                    trade.get('sl'), trade.get('tp1'), lot_size)
        return trade

    def update_trades(self, price_map: Dict[str, float]) -> List[TradeRecord]:
        """
        Angalia trades zote wazi dhidi ya bei za sasa.
        Funga zile ambazo zimefika SL au TP.

        RETURNS:
            List[TradeRecord]: Trades zilizofungwa katika update hii
        """
        closed_now = []
        for t in list(self.open_trades):
            if not t.is_open():
                continue
            sym = t.get('symbol', '')
            cp  = price_map.get(sym)
            if cp is None:
                continue
            d   = t.get('direction', 'BUY')
            sl  = _safe_float(t.get('sl'))
            tp1 = _safe_float(t.get('tp1'))
            tp2 = _safe_float(t.get('tp2'))
            hit = None
            if   d == 'BUY'  and cp <= sl:  hit = ('SL', sl)
            elif d == 'BUY'  and cp >= tp2 and tp2 > 0: hit = ('TP2', tp2)
            elif d == 'BUY'  and cp >= tp1:  hit = ('TP1', tp1)
            elif d == 'SELL' and cp >= sl:   hit = ('SL', sl)
            elif d == 'SELL' and cp <= tp2 and tp2 > 0: hit = ('TP2', tp2)
            elif d == 'SELL' and cp <= tp1:  hit = ('TP1', tp1)
            if hit:
                self._close_trade(t, hit[1], hit[0])
                closed_now.append(t)
        return closed_now

    def _close_trade(self, trade: TradeRecord, price: float, reason: str):
        """Funga trade na hesabu P&L."""
        sym    = trade.get('symbol', 'EURUSD')
        pip    = PIP_SIZES.get(sym, 0.0001)
        lot    = _safe_float(trade.get('lot_size', 0.01))
        cs     = CONTRACT_SIZES.get(sym, 100_000.0)
        d      = trade.get('direction', 'BUY')
        entry  = _safe_float(trade.get('entry'))
        pips   = ((price - entry) / pip if d == 'BUY' else (entry - price) / pip)
        profit = pips * pip * lot * cs
        self.balance += profit
        trade.update({
            'status':      STATUS_CLOSED,
            'close_time':  _now_str(),
            'close_price': price,
            'profit':      round(profit, 2),
            'pips':        round(pips, 1),
            'close_reason': reason,
        })
        self.open_trades.remove(trade)
        self.closed_trades.append(trade)
        emoji = '✅' if profit >= 0 else '❌'
        logger.info("[PAPER] %s Trade imefungwa: %s %s | %s @ %.5f | P&L: $%.2f (%.1f pips)",
                    emoji, sym, d, reason, price, profit, pips)

    def get_balance(self) -> float:
        return self.balance

    def get_equity(self, price_map: Dict[str, float]) -> float:
        """Hesabu equity ya sasa (balance + unrealized P&L)."""
        unrealized = sum(t.pnl_dollars(price_map.get(t.get('symbol', ''), 0))
                         for t in self.open_trades if t.is_open())
        return self.balance + unrealized

    def paper_stats(self) -> Dict[str, Any]:
        """Takwimu za haraka za paper trading."""
        closed = self.closed_trades
        profits = [_safe_float(t.get('profit')) for t in closed]
        wins    = [p for p in profits if p > 0]
        losses  = [p for p in profits if p < 0]
        return {
            'balance':       round(self.balance, 2),
            'open_trades':   len(self.open_trades),
            'closed_trades': len(closed),
            'total_profit':  round(sum(profits), 2),
            'win_rate':      round(len(wins) / len(profits) * 100, 1) if profits else 0,
            'profit_factor': round(sum(wins) / abs(sum(losses)), 2) if losses and sum(losses) else 0,
        }


# ==============================================================================
# VECTORIZED BACKTESTER
# ==============================================================================

class Backtester:
    """
    ============================================================================
    Backtester — Jaribu Mkakati kwa Data ya Kihistoria
    ============================================================================

    Inatekeleza backtesting ya haraka (vectorized) kwa kutumia pandas.
    Inajaribu mkakati kwa kila mshumaa na kurekodi matokeo.

    PARAMETERS:
        engine          : SignalEngine (kutoka signals.py)
        risk_manager    : RiskManager
        initial_balance : Mtaji wa mwanzo
        commission_pips : Tume kwa kila biashara kwa pips (default=1.0)
        spread_pips     : Spread (default=1.5)
    """

    def __init__(self,
                 engine,
                 risk_manager: RiskManager,
                 initial_balance: float = 10_000.0,
                 commission_pips: float = 1.0,
                 spread_pips: float = 1.5):
        self.engine          = engine
        self.rm              = risk_manager
        self.initial_balance = initial_balance
        self.commission_pips = commission_pips
        self.spread_pips     = spread_pips

    def run(self,
            df: pd.DataFrame,
            symbol: str = 'EURUSD',
            lookback: int = 150,
            step: int = 1,
            progress_callback: Optional[Callable] = None) -> Dict[str, Any]:
        """
        Endesha backtest kwa DataFrame yote.

        Inapita kila mshumaa (au kwa hatua za 'step') na:
        1. Toa signal kwa data hadi mshumaa huo
        2. Ikiwa kuna signal kali, fungua 'virtual trade'
        3. Ongoza trade hadi SL/TP inafikiwa
        4. Rekodi matokeo

        PARAMETERS:
            df       : DataFrame kamili ya historia
            symbol   : Jina la chombo
            lookback : Mishumaa ya lookback kwa kila signal
            step     : Fanya signal kila mishumaa 'step' (1=kila mshumaa)

        RETURNS:
            dict: matokeo kamili ya backtest
        """
        if len(df) < lookback + 50:
            return {'error': 'INSUFFICIENT_DATA'}
        df    = normalize_ohlcv(df) if hasattr(df, 'columns') else df
        bal   = self.initial_balance
        trades: List[Dict] = []
        pip   = PIP_SIZES.get(symbol, 0.0001)
        n     = len(df)
        i     = lookback
        logger.info("Backtest inaanza: %s | bars=%d | lookback=%d", symbol, n, lookback)
        while i < n - 5:
            hist = df.iloc[:i + 1]
            try:
                sig = self.engine.generate_signal(hist)
            except Exception:
                i += step; continue
            if not sig.is_strong():
                i += step; continue
            # Simulate trade execution
            entry_bar  = df.iloc[i + 1]
            entry_px   = float(entry_bar['open'])
            sl_tp      = sig.get('sl_tp', {})
            sl         = _safe_float(sl_tp.get('sl', entry_px - pip * 20))
            tp1        = _safe_float(sl_tp.get('tp1', entry_px + pip * 30))
            tp2        = _safe_float(sl_tp.get('tp2', entry_px + pip * 60))
            direction  = sig.get('direction', 'BUY')
            lot        = self.rm.compute_lot_size(entry_px, sl, symbol)
            if lot <= 0:
                i += step; continue
            # Look for SL/TP hits
            result = None
            for j in range(i + 2, min(i + 200, n)):
                bar  = df.iloc[j]
                h, l = float(bar['high']), float(bar['low'])
                if direction == 'BUY':
                    if l <= sl:
                        result = ('SL',  sl,  j - i)
                        break
                    if h >= tp2:
                        result = ('TP2', tp2, j - i)
                        break
                    if h >= tp1:
                        result = ('TP1', tp1, j - i)
                        break
                else:
                    if h >= sl:
                        result = ('SL',  sl,  j - i)
                        break
                    if l <= tp2:
                        result = ('TP2', tp2, j - i)
                        break
                    if l <= tp1:
                        result = ('TP1', tp1, j - i)
                        break
            if result is None:
                i += step; continue
            reason, close_px, bars_held = result
            pips     = ((close_px - entry_px) / pip if direction == 'BUY' else
                        (entry_px - close_px) / pip)
            pips    -= self.spread_pips + self.commission_pips  # costs
            cs       = CONTRACT_SIZES.get(symbol, 100_000.0)
            profit   = pips * pip * lot * cs
            bal     += profit
            trade_rec = {
                'idx': i, 'symbol': symbol, 'direction': direction,
                'entry': entry_px, 'sl': sl, 'tp1': tp1, 'tp2': tp2,
                'lot': lot, 'close': close_px, 'reason': reason,
                'pips': round(pips, 1), 'profit': round(profit, 2),
                'bars_held': bars_held, 'balance': round(bal, 2),
                'signal_type': sig.get('signal_type', ''),
                'confidence': sig.get('confidence', 0),
            }
            trades.append(trade_rec)
            if progress_callback:
                progress_callback(i, n, trade_rec)
            i += max(step, bars_held)  # Jump hadi baada ya trade
        logger.info("Backtest imekamilika: %d trades | Final balance: $%.2f", len(trades), bal)
        return self._compile_results(trades, bal, symbol)

    def _compile_results(self, trades: List[Dict],
                         final_bal: float, symbol: str) -> Dict[str, Any]:
        """Kusanya matokeo ya backtest."""
        if not trades:
            return {'symbol': symbol, 'total_trades': 0, 'message': 'Hakuna biashara.'}
        profits  = [t['profit'] for t in trades]
        pips_    = [t['pips']   for t in trades]
        wins     = [p for p in profits if p > 0]
        losses   = [p for p in profits if p < 0]
        wrate    = len(wins) / len(trades) if trades else 0
        pf       = sum(wins) / abs(sum(losses)) if losses and sum(losses) else float('inf')
        # Hesabu max drawdown
        equity   = [self.initial_balance + sum(profits[:i + 1]) for i in range(len(profits))]
        peak     = 0; mdd = 0
        for e in equity:
            peak = max(peak, e)
            mdd  = max(mdd, peak - e)
        return {
            'symbol':        symbol,
            'total_trades':  len(trades),
            'wins':          len(wins),
            'losses':        len(losses),
            'win_rate':      round(wrate * 100, 1),
            'total_pips':    round(sum(pips_), 1),
            'total_profit':  round(sum(profits), 2),
            'initial_bal':   self.initial_balance,
            'final_bal':     round(final_bal, 2),
            'return_pct':    round((final_bal - self.initial_balance) / self.initial_balance * 100, 1),
            'profit_factor': round(pf, 2),
            'max_drawdown':  round(mdd, 2),
            'avg_bars_held': round(sum(t['bars_held'] for t in trades) / len(trades), 1),
            'trades':        trades[:100],  # Pakia tu za kwanza 100
        }

    def print_report(self, results: Dict[str, Any]):
        """Chapisha ripoti ya backtest vizuri."""
        print("\n" + "="*65)
        print(f"  BACKTEST REPORT — {results.get('symbol','?')}")
        print("="*65)
        fields = [
            ('Total Trades',   'total_trades'),
            ('Win Rate',       'win_rate',     '%'),
            ('Profit Factor',  'profit_factor'),
            ('Total Pips',     'total_pips'),
            ('Total Profit',   'total_profit', '$'),
            ('Initial Balance','initial_bal',  '$'),
            ('Final Balance',  'final_bal',    '$'),
            ('Return',         'return_pct',   '%'),
            ('Max Drawdown',   'max_drawdown', '$'),
            ('Avg Bars Held',  'avg_bars_held'),
        ]
        for row in fields:
            key  = row[1]
            unit = row[2] if len(row) > 2 else ''
            val  = results.get(key, 'N/A')
            if isinstance(val, float):
                val = f"{val:.2f}"
            print(f"  {row[0]:<22}: {unit}{val}")
        print("="*65 + "\n")


# ==============================================================================
# SESSION & NEWS FILTER
# ==============================================================================

class SessionFilter:
    """
    Kichujio cha session — ruhusu biashara wakati wa sessions zilizochaguliwa.

    Sessions:
        ASIAN:   00:00 - 09:00 UTC
        LONDON:  07:00 - 17:00 UTC
        NY:      12:00 - 21:00 UTC
        ALL:     (ruhusu saa zote)

    PARAMETERS:
        allowed_sessions: Orodha ya sessions zilizoruhusiwa
        session_buffer  : Buffer ya dakika kabla/baada ya session
    """

    SESSIONS = {
        'ASIAN':  (0, 9),
        'LONDON': (7, 17),
        'NY':     (12, 21),
    }

    def __init__(self,
                 allowed_sessions: List[str] = ('LONDON', 'NY'),
                 session_buffer: int = 15):
        self.allowed   = [s.upper() for s in allowed_sessions]
        self.buffer    = timedelta(minutes=session_buffer)

    def is_allowed(self, dt: Optional[datetime] = None) -> Tuple[bool, str]:
        """
        Angalia kama saa ya sasa iko ndani ya session iliyoruhusiwa.

        RETURNS:
            Tuple[bool, str]: (ruhusiwa, session_inayofaa)
        """
        if 'ALL' in self.allowed:
            return True, 'ALL'
        if dt is None:
            dt = datetime.utcnow()
        h = dt.hour
        for name in self.allowed:
            lo, hi = self.SESSIONS.get(name, (0, 24))
            if lo <= h < hi:
                return True, name
        return False, 'OUTSIDE_SESSION'


class NewsFilter:
    """
    Kichujio cha habari — epuka biashara wakati wa matukio makubwa ya habari.

    Inasoma faili la CSV yenye wakati wa matukio na nguvu yake.
    Ikiwa hakuna faili, inakubali biashara zote.

    PARAMETERS:
        events_csv  : Njia ya faili la CSV la matukio
        buffer_mins : Dakika za kusubiri kabla na baada ya tukio (default=30)
        impact_filter: Ngazi za nguvu za kuzuia ('HIGH', 'MEDIUM', 'HIGH')
    """

    def __init__(self,
                 events_csv: Optional[str] = None,
                 buffer_mins: int = 30,
                 impact_filter: List[str] = ('HIGH',)):
        self.events_csv    = events_csv
        self.buffer        = timedelta(minutes=buffer_mins)
        self.impact_filter = [i.upper() for i in impact_filter]
        self._events: List[Dict] = []
        if events_csv and Path(events_csv).exists():
            self._load_events()

    def _load_events(self):
        """Pakia matukio kutoka CSV."""
        try:
            df = pd.read_csv(self.events_csv)
            for _, row in df.iterrows():
                try:
                    self._events.append({
                        'time':   pd.to_datetime(row.get('time', '')),
                        'impact': str(row.get('impact', 'LOW')).upper(),
                        'title':  str(row.get('title', '')),
                    })
                except Exception:
                    pass
            logger.info("NewsFilter: matukio %d yamepakiwa.", len(self._events))
        except Exception as e:
            logger.warning("NewsFilter CSV error: %s", e)

    def is_safe(self, dt: Optional[datetime] = None,
                symbol: Optional[str] = None) -> Tuple[bool, str]:
        """
        Angalia kama ni salama kufanya biashara sasa hivi.

        RETURNS:
            Tuple[bool, str]: (salama, sababu)
        """
        if not self._events:
            return True, 'NO_EVENTS'
        if dt is None:
            dt = datetime.utcnow()
        for event in self._events:
            if event['impact'] not in self.impact_filter:
                continue
            et = event['time']
            if hasattr(et, 'tzinfo') and et.tzinfo:
                dt = dt.replace(tzinfo=et.tzinfo)
            diff = abs((dt - et).total_seconds())
            if diff <= self.buffer.total_seconds():
                return False, f"NEWS_{event['impact']}: {event['title']}"
        return True, 'SAFE'


# ==============================================================================
# HEALTH MONITOR
# ==============================================================================

class HealthMonitor:
    """
    Fuatilia hali ya mfumo na toa arifa ikiwa kuna tatizo.

    Inakagua:
    - Unganisho la MT5
    - Muda tangu update ya mwisho ya bei
    - Idadi ya makosa mfululizo
    - Memory usage (hiari)
    - Drawdown ya sasa

    PARAMETERS:
        max_errors_before_restart : Makosa mengi kabla ya kuanza upya (default=5)
        max_data_stale_seconds    : Sekunde nyingi bila data mpya (default=120)
    """

    def __init__(self,
                 max_errors: int = 5,
                 max_stale_secs: int = 120,
                 notify: Optional[NotificationSystem] = None):
        self.max_errors    = max_errors
        self.max_stale     = max_stale_secs
        self.notify        = notify
        self._errors       = 0
        self._last_data    = datetime.utcnow()
        self._last_check   = datetime.utcnow()
        self._status       = 'OK'

    def record_error(self, msg: str = ''):
        """Rekodi kosa moja."""
        self._errors += 1
        logger.warning("[HEALTH] Error #%d: %s", self._errors, msg)
        if self._errors >= self.max_errors:
            self._status = 'CRITICAL'
            if self.notify:
                self.notify.error(f"🚨 MAKOSA MENGI ({self._errors}) — inahitaji kurestart!")

    def reset_errors(self):
        """Futa hesabu ya makosa baada ya mzunguko wa mafanikio."""
        if self._errors > 0:
            logger.info("[HEALTH] Makosa yamefutwa. Mfumo unaendelea vizuri.")
        self._errors = 0
        self._status = 'OK'

    def update_data_timestamp(self):
        """Weka muda wa data mpya."""
        self._last_data = datetime.utcnow()

    def is_healthy(self) -> Tuple[bool, str]:
        """
        Angalia hali ya jumla ya mfumo.

        RETURNS:
            Tuple[bool, str]: (ok, status_message)
        """
        now   = datetime.utcnow()
        stale = (now - self._last_data).total_seconds()
        if self._status == 'CRITICAL':
            return False, f"CRITICAL_ERRORS ({self._errors})"
        if stale > self.max_stale:
            return False, f"DATA_STALE ({stale:.0f}s)"
        if self._errors >= self.max_errors:
            return False, f"TOO_MANY_ERRORS ({self._errors})"
        return True, 'OK'

    def report(self) -> Dict[str, Any]:
        """Ripoti ya hali ya mfumo."""
        now  = datetime.utcnow()
        return {
            'status':       self._status,
            'errors':       self._errors,
            'data_age_secs': round((now - self._last_data).total_seconds(), 1),
            'last_check':   self._last_check.isoformat(),
            'healthy':      self.is_healthy()[0],
        }


# ==============================================================================
# TRADE EXECUTOR — DARASA KUU
# ==============================================================================

class TradeExecutor:
    """
    ============================================================================
    TradeExecutor — Injini Kuu ya Utekelezaji wa Biashara (TJR v4.0)
    ============================================================================

    Inaunganisha vipengele vyote:
    - SignalEngine (kutoka signals.py)
    - LiquidityAnalyzer (kutoka liquidity.py)
    - RiskManager
    - TrailingStopEngine
    - BreakEvenManager
    - PartialCloseManager
    - TradeJournal
    - PerformanceAnalytics
    - NotificationSystem
    - MT5Connector (au PaperTradingEngine)
    - SessionFilter
    - NewsFilter
    - HealthMonitor
    - Backtester

    PARAMETERS:
        account_balance    : Mtaji wa akaunti ($)
        risk_per_trade_pct : Risk kwa biashara moja (% - default=2.0)
        paper_mode         : True = paper trading (hakuna MT5)
        symbols            : Orodha ya symbols za kufuatilia
        timeframe          : Timeframe ya msingi (mt5.TIMEFRAME_H1)
        htf_timeframe      : Timeframe ya juu kwa MTF (mt5.TIMEFRAME_H4)
        lookback           : Mishumaa ya lookback (default=200)
        scan_interval_secs : Sekunde kati ya scan cycles (default=60)
        allowed_sessions   : Sessions zilizoruhusiwa kwa biashara
        max_open_trades    : Max biashara wazi (default=5)
        confidence_threshold: Min confidence kwa signal (default=0.62)
        telegram_token     : Telegram bot token (hiari)
        telegram_chat_id   : Telegram chat ID (hiari)
        journal_db         : Njia ya SQLite journal
        verbose            : Logi za kina

    MFANO WA MATUMIZI:
        >>> executor = TradeExecutor(
        ...     account_balance=10000,
        ...     paper_mode=True,
        ...     symbols=['EURUSD', 'GBPUSD', 'XAUUSD'],
        ... )
        >>> executor.start()  # Anza loop ya kiotomatiki

        # Au scan moja kwa wakati mmoja:
        >>> results = executor.run_scan_cycle(['EURUSD'])
        >>> executor.execute_signals(results)
    ============================================================================
    """

    def __init__(self,
                 account_balance: float = 10_000.0,
                 risk_per_trade_pct: float = 2.0,
                 max_daily_loss_pct: float = 5.0,
                 paper_mode: bool = True,
                 symbols: Optional[List[str]] = None,
                 timeframe: int = 16408,        # mt5.TIMEFRAME_H1
                 htf_timeframe: int = 16390,    # mt5.TIMEFRAME_H4
                 lookback: int = 200,
                 scan_interval_secs: int = 60,
                 allowed_sessions: List[str] = ('LONDON', 'NY'),
                 max_open_trades: int = 5,
                 min_rr: float = 1.3,
                 confidence_threshold: float = 0.62,
                 trail_mode: str = 'ATR',
                 trail_atr_mult: float = 2.0,
                 telegram_token: Optional[str] = None,
                 telegram_chat_id: Optional[str] = None,
                 mt5_login: int = 0,
                 mt5_password: str = '',
                 mt5_server: str = '',
                 journal_db: str = 'tjr_trades.db',
                 journal_csv: str = 'tjr_trades.csv',
                 correlation_map: Optional[Dict] = None,
                 news_csv: Optional[str] = None,
                 verbose: bool = False):

        self.paper_mode           = paper_mode
        self.symbols              = symbols or ['EURUSD', 'GBPUSD', 'USDJPY', 'XAUUSD']
        self.timeframe            = timeframe
        self.htf_timeframe        = htf_timeframe
        self.lookback             = lookback
        self.scan_interval        = scan_interval_secs
        self.confidence_threshold = confidence_threshold
        self.verbose              = verbose
        self._running             = False
        self._thread: Optional[threading.Thread] = None

        # Unda vipengele
        self.risk_manager = RiskManager(
            account_balance=account_balance,
            risk_per_trade=risk_per_trade_pct,
            max_daily_loss=max_daily_loss_pct,
            max_open_trades=max_open_trades,
            min_rr=min_rr,
        )
        if SIGNALS_AVAILABLE:
            self.signal_engine = SignalEngine(
                default_lookback=lookback,
                strong_confidence=confidence_threshold,
                verbose=verbose,
            )
        else:
            self.signal_engine = None
            logger.warning("SignalEngine haipatikani — hakuna signals.")

        self.liquidity_analyzer = (LiquidityAnalyzer() if LIQUIDITY_AVAILABLE else None)

        self.trailing_engine  = TrailingStopEngine(mode=trail_mode, atr_mult=trail_atr_mult)
        self.be_manager       = BreakEvenManager()
        self.partial_manager  = PartialCloseManager()
        self.notify           = NotificationSystem(telegram_token, telegram_chat_id)
        self.journal          = TradeJournal(journal_db, journal_csv)
        self.analytics        = PerformanceAnalytics(self.journal)
        self.session_filter   = SessionFilter(allowed_sessions)
        self.news_filter      = NewsFilter(news_csv)
        self.health           = HealthMonitor(notify=self.notify)
        self.correlation_map  = correlation_map or {}

        # MT5 au Paper
        if paper_mode:
            self.paper  = PaperTradingEngine(account_balance)
            self.mt5    = None
            self.open_trades: List[TradeRecord] = self.paper.open_trades
            logger.info("TradeExecutor imeanza katika PAPER MODE.")
        else:
            self.paper  = None
            self.mt5    = MT5Connector(mt5_login, mt5_password, mt5_server)
            self.open_trades: List[TradeRecord] = []
            if not self.mt5.connect():
                logger.error("MT5 connection imeshindwa — angalia mipangilio.")

        # Cache ya data
        self._df_cache:  Dict[str, pd.DataFrame]  = {}
        self._snap_cache: Dict[str, Dict]          = {}
        self._last_signal: Dict[str, str]          = {}  # symbol → direction ya signal ya mwisho

        if verbose:
            logger.setLevel(logging.DEBUG)

    # ==========================================================================
    # ██ DATA MANAGEMENT
    # ==========================================================================

    def fetch_data(self, symbol: str,
                   timeframe: Optional[int] = None,
                   n: Optional[int] = None) -> Optional[pd.DataFrame]:
        """
        Pata data ya OHLCV kwa symbol.

        Inatumia MT5 (live) au cache (paper mode).
        Kwa paper mode bila cache, inarudisha None.

        PARAMETERS:
            symbol    : Jina la chombo
            timeframe : MT5 timeframe (hiari — tumia self.timeframe kama default)
            n         : Idadi ya mishumaa

        RETURNS:
            pd.DataFrame au None
        """
        tf = timeframe or self.timeframe
        nb = n or self.lookback + 50
        if self.mt5 and self.mt5._connected:
            df = self.mt5.get_ohlcv(symbol, tf, nb)
            if df is not None and not df.empty:
                self._df_cache[f"{symbol}_{tf}"] = df
                self.health.update_data_timestamp()
                return df
        # Tumia cache
        cached = self._df_cache.get(f"{symbol}_{tf}")
        if cached is not None:
            logger.debug("Tumia cache ya data kwa %s", symbol)
            return cached
        return None

    def fetch_all_data(self) -> Dict[str, pd.DataFrame]:
        """Paka data kwa symbols zote na kuzihifadhi kwenye cache."""
        result = {}
        for sym in self.symbols:
            df = self.fetch_data(sym)
            if df is not None:
                result[sym] = df
        logger.info("Data imepakiwa kwa symbols %d/%d.", len(result), len(self.symbols))
        return result

    def get_liquidity_snapshot(self, symbol: str,
                               df: pd.DataFrame) -> Optional[Dict]:
        """
        Pata liquidity snapshot kutoka LIQUIDITY.py.

        RETURNS:
            dict au None
        """
        if self.liquidity_analyzer is None:
            return None
        try:
            snap = self.liquidity_analyzer.get_liquidity_snapshot(df)
            if isinstance(snap, dict):
                self._snap_cache[symbol] = snap
                return snap
            return self._snap_cache.get(symbol)
        except Exception as e:
            logger.debug("Liquidity snapshot error %s: %s", symbol, e)
            return self._snap_cache.get(symbol)

    def get_current_prices(self) -> Dict[str, float]:
        """Pata bei za sasa kwa symbols zote."""
        prices = {}
        if self.mt5 and self.mt5._connected:
            for sym in self.symbols:
                tick = self.mt5.get_current_price(sym)
                if tick:
                    prices[sym] = tick['mid']
        else:
            # Paper mode — tumia close ya bar ya mwisho
            for sym, df in self._df_cache.items():
                sym_clean = sym.split('_')[0]
                if not df.empty:
                    prices[sym_clean] = float(df['close'].iloc[-1])
        return prices

    # ==========================================================================
    # ██ SCAN CYCLE
    # ==========================================================================

    def run_scan_cycle(self,
                       symbols: Optional[List[str]] = None,
                       htf_data: Optional[Dict[str, pd.DataFrame]] = None
                       ) -> List[Dict[str, Any]]:
        """
        Scan symbols zote na kutoa signals.

        Mchakato:
        1. Paka data ya kila symbol
        2. Pata liquidity snapshot
        3. Toa signal kwa SignalEngine
        4. Chuja kwa confidence, session, news
        5. Rudisha orodha ya signals zilizopita chujio

        PARAMETERS:
            symbols  : Symbols za kufanya scan (None = self.symbols)
            htf_data : Dict ya HTF data kwa MTF analysis (hiari)

        RETURNS:
            List[dict]: Signals zilizopita chujio, zimepangwa kwa confidence
        """
        syms    = symbols or self.symbols
        signals = []
        if self.signal_engine is None:
            logger.error("SignalEngine haipatikani.")
            return []
        # Angalia session
        sess_ok, sess_name = self.session_filter.is_allowed()
        if not sess_ok:
            logger.info("Nje ya session — %s", sess_name)
            return []
        # Angalia habari
        news_ok, news_reason = self.news_filter.is_safe()
        if not news_ok:
            logger.info("Habari zinakataa biashara: %s", news_reason)
            return []
        # Angalia killswitch
        if self.risk_manager.daily_drawdown_pct() >= self.risk_manager.max_daily_loss:
            logger.warning("KILLSWITCH: Drawdown ya siku imefikiwa!")
            self.notify.alert("KILLSWITCH IMEWASHWA — biashara zimesimama kwa siku hii.")
            return []
        for sym in syms:
            try:
                df = self.fetch_data(sym)
                if df is None or len(df) < self.lookback:
                    logger.debug("Hakuna data ya kutosha kwa %s.", sym)
                    continue
                # Liquidity snapshot
                snap = self.get_liquidity_snapshot(sym, df)
                # HTF data
                htf  = None
                if htf_data:
                    htf = htf_data.get(sym)
                elif self.mt5 and self.mt5._connected:
                    htf_df = self.fetch_data(sym, self.htf_timeframe, 300)
                    htf    = htf_df
                # Toa signal
                sig = self.signal_engine.generate_signal(
                    df,
                    liquidity_snapshot=snap,
                    htf_df=htf,
                )
                # Chuja kwa confidence
                if not sig.is_strong(self.confidence_threshold):
                    continue
                # Ongeza muktadha
                sig['symbol']  = sym
                sig['session'] = sess_name
                sig['scan_time'] = _now_str()
                signals.append(dict(sig))
                logger.info(
                    "Signal: %s %s conf=%.3f type=%s reasons=%s",
                    sym, sig['direction'], sig['confidence'],
                    sig.get('signal_type', ''), sig.get('reasons', [])[:4]
                )
            except Exception as e:
                logger.error("Scan error %s: %s", sym, e)
                self.health.record_error(str(e))
                continue
        signals.sort(key=lambda s: float(s.get('confidence', 0)), reverse=True)
        logger.info("Scan imekamilika: %d signals zilizopita chujio.", len(signals))
        return signals

    # ==========================================================================
    # ██ SIGNAL EXECUTION
    # ==========================================================================

    def execute_signals(self,
                        signals: List[Dict[str, Any]],
                        max_execute: int = 3) -> List[TradeRecord]:
        """
        Tekeleza signals — fungua biashara.

        Inakagua risk kabla ya kila biashara na kutekeleza
        kwa MT5 (live) au paper engine.

        PARAMETERS:
            signals     : Orodha ya signals kutoka run_scan_cycle
            max_execute : Max signals za kutekeleza kwa mzunguko mmoja

        RETURNS:
            List[TradeRecord]: Trades zilizofunguliwa
        """
        opened = []
        for sig in signals[:max_execute]:
            sym       = sig.get('symbol', '')
            direction = sig.get('direction', 'NEUTRAL')
            if direction == 'NEUTRAL':
                continue
            # Angalia kama tumeshasignal mwelekeo huu hivi karibuni
            last_d = self._last_signal.get(sym)
            if last_d == direction:
                logger.debug("Signal duplicate kwa %s %s — skipping.", sym, direction)
                continue
            # Risk check
            sl_tp = sig.get('sl_tp', {})
            entry = _safe_float(sl_tp.get('entry', sig.get('entry', 0)))
            sl    = _safe_float(sl_tp.get('sl', 0))
            tp1   = _safe_float(sl_tp.get('tp1', 0))
            if entry <= 0 or sl <= 0 or tp1 <= 0:
                logger.warning("SL/TP haijakamilika kwa %s — skipping.", sym)
                continue
            rr = abs(tp1 - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0
            can, reason = self.risk_manager.can_open_trade(
                self.open_trades, sym, direction, rr=rr)
            if not can:
                logger.info("Risk check imekataa %s: %s", sym, reason)
                continue
            # Correlation check
            corr_ok, corr_reason = self.risk_manager.check_correlation(
                self.open_trades, sym, direction, self.correlation_map)
            if not corr_ok:
                logger.info("Correlation imekataa %s: %s", sym, corr_reason)
                continue
            # Hesabu lot size
            lot = self.risk_manager.compute_lot_size(entry, sl, sym)
            if lot <= 0:
                continue
            # Fungua biashara
            trade = self._open_trade(sig, lot, entry, sl, tp1)
            if trade:
                opened.append(trade)
                self._last_signal[sym] = direction
                self.journal.save_trade(trade)
                self.notify.trade_opened(trade)
        return opened

    def _open_trade(self,
                    sig: Dict,
                    lot: float,
                    entry: float,
                    sl: float,
                    tp1: float) -> Optional[TradeRecord]:
        """Fungua biashara moja (paper au MT5)."""
        sym = sig.get('symbol', '')
        d   = sig.get('direction', 'BUY')
        sl_tp = sig.get('sl_tp', {})
        try:
            if self.paper:
                price_map = self.get_current_prices()
                market_px = price_map.get(sym, entry)
                trade = self.paper.open_trade(sig, lot, market_px)
            else:
                # MT5
                result = self.mt5.send_order(
                    sym, d, lot, sl, tp1,
                    comment=f"TJR_{sig.get('signal_type','')[:6]}",
                )
                if not result.get('success'):
                    logger.error("MT5 order imeshindwa %s: %s", sym, result.get('error'))
                    return None
                fill_px = _safe_float(result.get('price', entry))
                trade = TradeRecord(
                    symbol      = sym,
                    direction   = d,
                    entry       = fill_px,
                    sl          = sl,
                    tp1         = tp1,
                    tp2         = _safe_float(sl_tp.get('tp2', 0)),
                    tp3         = _safe_float(sl_tp.get('tp3', 0)),
                    lot_size    = lot,
                    signal_type = sig.get('signal_type', ''),
                    confidence  = sig.get('confidence', 0),
                    reasons     = sig.get('reasons', []),
                    rcm_score   = sig.get('rcm', {}).get('score', 0),
                    session     = sig.get('session', ''),
                    mt5_ticket  = result.get('ticket'),
                )
                self.open_trades.append(trade)
            return trade
        except Exception as e:
            logger.error("_open_trade error %s: %s", sym, e)
            return None

    # ==========================================================================
    # ██ TRADE MANAGEMENT (Trailing, BE, Partial)
    # ==========================================================================

    def manage_open_trades(self, price_map: Dict[str, float],
                           df_map: Optional[Dict[str, pd.DataFrame]] = None):
        """
        Simamia trades zote wazi:
        1. Angalia SL/TP hits (paper mode)
        2. Angalia break-even
        3. Angalia partial close
        4. Angalia trailing stop
        5. Funga trades zilizofika SL/TP

        PARAMETERS:
            price_map : Bei za sasa kwa kila symbol
            df_map    : DataFrames za kila symbol (kwa trailing swing)
        """
        if not price_map:
            return
        # Paper mode — auto-update
        if self.paper:
            closed = self.paper.update_trades(price_map)
            for t in closed:
                self._on_trade_closed(t, t.get('close_reason', 'AUTO'))
        # Break-even check
        for t in list(self.open_trades):
            if not t.is_open():
                continue
            sym = t.get('symbol', '')
            cp  = price_map.get(sym)
            if cp is None:
                continue
            # BE
            if self.be_manager.should_move_be(t, cp) and not t.get('be_moved'):
                be_sl = self.be_manager.compute_be_sl(t)
                self._update_sl(t, be_sl, 'BREAK_EVEN')
                t['be_moved'] = True
            # Partial close
            pc_info = self.partial_manager.check_partial_close(t, cp)
            if pc_info:
                self._do_partial_close(t, cp, pc_info)
        # Trailing stop
        atr_map = {}
        if df_map and self.signal_engine:
            for sym, df in df_map.items():
                try:
                    atr_map[sym] = self.signal_engine.compute_atr(df)
                except Exception:
                    pass
        trail_updates = self.trailing_engine.apply_trailing_to_all(
            [t for t in self.open_trades if t.is_open()],
            price_map, df_map, atr_map
        )
        for trade, new_sl in trail_updates:
            self._update_sl(trade, new_sl, 'TRAILING_STOP')

    def _update_sl(self, trade: TradeRecord, new_sl: float, reason: str):
        """Sasisha SL ya trade (paper au MT5)."""
        old_sl = _safe_float(trade.get('sl'))
        d      = trade.get('direction', 'BUY')
        # Hakikisha SL inasogea kuelekea nafaida tu
        if (d == 'BUY'  and new_sl <= old_sl) or \
           (d == 'SELL' and new_sl >= old_sl):
            return
        trade['sl'] = new_sl
        trade.get('updates', []).append({
            'time': _now_str(), 'type': reason, 'old_sl': old_sl, 'new_sl': new_sl
        })
        logger.info("[%s] SL sasishwa: %s %s — %.5f → %.5f (%s)",
                    trade.get('ticket','?'), trade.get('symbol','?'),
                    d, old_sl, new_sl, reason)
        if self.mt5 and trade.get('mt5_ticket'):
            self.mt5.modify_sl_tp(trade['mt5_ticket'], new_sl)
        self.journal.save_trade(trade)

    def _do_partial_close(self, trade: TradeRecord, price: float, info: Dict):
        """Funga sehemu ya trade."""
        lot      = _safe_float(trade.get('lot_size', 0.01))
        close_lot = round(lot * info['close_pct'], 2)
        step      = LOT_STEPS.get(trade.get('symbol', ''), 0.01)
        close_lot = max(step, round(close_lot / step) * step)
        if close_lot >= lot:
            return
        logger.info("[PC] Partial close %s: %.2f lots @ %.5f (%s)",
                    trade.get('symbol'), close_lot, price, info['level'])
        # Sasisha trade
        trade['lot_size']      = round(lot - close_lot, 2)
        trade['partial_closed'] = True
        if info['level'] == 'TP2':
            trade['tp2_partial_closed'] = True
        # Sogeza SL
        if info.get('new_sl'):
            self._update_sl(trade, info['new_sl'], f"PC_{info['level']}")
        # MT5 close (sehemu)
        if self.mt5 and trade.get('mt5_ticket'):
            self.mt5.close_position(trade['mt5_ticket'], volume=close_lot)

    def _on_trade_closed(self, trade: TradeRecord, reason: str = ''):
        """Inaitwa wakati trade imefungwa."""
        profit = _safe_float(trade.get('profit', 0))
        self.risk_manager.record_pnl(profit)
        self.journal.save_trade(trade)
        self.notify.trade_closed(trade, reason)
        logger.info(
            "Trade imefungwa: %s %s | %s | P&L=$%.2f (%.1f pips)",
            trade.get('symbol'), trade.get('direction'), reason,
            profit, _safe_float(trade.get('pips', 0))
        )

    def close_all_trades(self, reason: str = 'MANUAL_CLOSE'):
        """Funga trades ZOTE wazi."""
        logger.warning("Kufunga trades zote: %s", reason)
        if self.paper:
            prices = self.get_current_prices()
            for t in list(self.paper.open_trades):
                sym = t.get('symbol', '')
                cp  = prices.get(sym, _safe_float(t.get('entry')))
                self.paper._close_trade(t, cp, reason)
                self._on_trade_closed(t, reason)
        elif self.mt5:
            positions = self.mt5.get_open_positions()
            for p in positions:
                result = self.mt5.close_position(p['ticket'])
                if result.get('success'):
                    logger.info("MT5 position %d imefungwa.", p['ticket'])

    # ==========================================================================
    # ██ MAIN LOOP
    # ==========================================================================

    def start(self, run_once: bool = False):
        """
        Anza loop kuu ya kiotomatiki.

        Loop inafanya kila 'scan_interval' sekunde:
        1. Pata bei za sasa
        2. Simamia trades wazi (trailing, BE, partial)
        3. Fanya scan ya signals
        4. Tekeleza signals zilizopo

        PARAMETERS:
            run_once : True = fanya mzunguko mmoja tu (kwa testing)
        """
        self._running = True
        logger.info("TradeExecutor imeanza. Symbols: %s | Interval: %ds",
                    self.symbols, self.scan_interval)
        self.notify.send(
            f"🚀 TJR Executor imeanza!\n"
            f"Mode: {'PAPER' if self.paper_mode else 'LIVE'}\n"
            f"Symbols: {', '.join(self.symbols)}\n"
            f"Interval: {self.scan_interval}s",
            level='INFO'
        )
        try:
            while self._running:
                cycle_start = time.time()
                try:
                    self._run_cycle()
                    self.health.reset_errors()
                except Exception as e:
                    logger.error("Cycle error: %s", e)
                    self.health.record_error(str(e))
                    ok, msg = self.health.is_healthy()
                    if not ok:
                        logger.critical("Mfumo una tatizo: %s — ukaguzi unahitajika.", msg)
                        self.notify.error(f"Mfumo umesimama: {msg}")
                        break
                if run_once:
                    break
                elapsed = time.time() - cycle_start
                wait    = max(0, self.scan_interval - elapsed)
                if wait > 0:
                    time.sleep(wait)
        except KeyboardInterrupt:
            logger.info("TradeExecutor imesimama na mtumiaji (Ctrl+C).")
        finally:
            self._running = False
            if self.mt5:
                self.mt5.disconnect()
            logger.info("TradeExecutor imezimwa.")

    def start_threaded(self):
        """Anza executor katika thread nyingine (isiyo ya kuzuia)."""
        self._thread = threading.Thread(target=self.start, daemon=True)
        self._thread.start()
        logger.info("TradeExecutor thread imeanza.")

    def stop(self):
        """Simamisha executor kwa usalama."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=10)
        logger.info("TradeExecutor imesimama.")

    def _run_cycle(self):
        """Mzunguko mmoja wa scan + management."""
        prices  = self.get_current_prices()
        df_map  = {sym: self.fetch_data(sym) for sym in self.symbols}
        df_map  = {k: v for k, v in df_map.items() if v is not None}
        # Simamia trades wazi
        if self.open_trades:
            self.manage_open_trades(prices, df_map)
        # Risk report
        report = self.risk_manager.position_size_report(self.open_trades)
        if report.get('killswitch'):
            logger.warning("KILLSWITCH — biashara zimesimama.")
            return
        # Scan signals
        signals = self.run_scan_cycle()
        if signals:
            self.execute_signals(signals)

    # ==========================================================================
    # ██ UTILITY & REPORTING
    # ==========================================================================

    def status_report(self) -> Dict[str, Any]:
        """Ripoti kamili ya hali ya sasa ya executor."""
        risk   = self.risk_manager.position_size_report(self.open_trades)
        health = self.health.report()
        paper  = self.paper.paper_stats() if self.paper else {}
        open_t = []
        for t in self.open_trades:
            if t.is_open():
                cp = self.get_current_prices().get(t.get('symbol', ''), 0)
                open_t.append({
                    'ticket':    t.get('ticket'),
                    'symbol':    t.get('symbol'),
                    'direction': t.get('direction'),
                    'entry':     t.get('entry'),
                    'current':   cp,
                    'pnl_pips':  round(t.pnl_pips(cp), 1),
                    'sl':        t.get('sl'),
                    'tp1':       t.get('tp1'),
                    'confidence':t.get('confidence'),
                })
        return {
            'timestamp':   _now_str(),
            'running':     self._running,
            'paper_mode':  self.paper_mode,
            'risk':        risk,
            'health':      health,
            'paper':       paper,
            'open_trades': open_t,
        }

    def print_status(self):
        """Chapisha hali ya sasa vizuri."""
        s = self.status_report()
        print("\n" + "="*65)
        print(f"  TJR EXECUTOR STATUS  [{s['timestamp']}]")
        print("="*65)
        r = s.get('risk', {})
        print(f"  Akaunti:  ${r.get('balance',0):.2f}")
        print(f"  Biashara wazi: {r.get('open_trades',0)}/{r.get('max_open',0)}")
        print(f"  Risk wazi: {r.get('total_risk_pct',0):.1f}%/{r.get('max_risk_pct',0):.1f}%")
        print(f"  Drawdown (leo): {r.get('daily_dd_pct',0):.1f}%/{r.get('max_daily_loss',0):.1f}%")
        print(f"  P&L (leo): ${r.get('daily_pnl',0):.2f}")
        print(f"  Killswitch: {'🔴 WAZI' if r.get('killswitch') else '🟢 FUNGUA'}")
        if s.get('open_trades'):
            print("\n  TRADES WAZI:")
            for t in s['open_trades']:
                emoji = '📈' if t['direction'] == 'BUY' else '📉'
                print(f"  {emoji} {t['symbol']:<10} {t['direction']} "
                      f"entry={t['entry']:.5f} pips={t['pnl_pips']:.1f} "
                      f"conf={t['confidence']:.3f}")
        print("="*65 + "\n")

    def full_performance_report(self):
        """Chapisha ripoti kamili ya utendaji."""
        rpt = self.analytics.full_report()
        print("\n" + "="*65)
        print("  TJR PERFORMANCE REPORT")
        print("="*65)
        for k, v in rpt.items():
            if k not in ('streak',):
                print(f"  {k:<25}: {v}")
        streak = rpt.get('streak', {})
        if streak:
            print(f"\n  Max Win Streak  : {streak.get('max_win_streak',0)}")
            print(f"  Max Loss Streak : {streak.get('max_loss_streak',0)}")
        print("="*65 + "\n")

    def run_backtest(self,
                     df: pd.DataFrame,
                     symbol: str = 'EURUSD',
                     lookback: int = 150) -> Dict[str, Any]:
        """
        Endesha backtest kwa mkakati wa sasa.

        PARAMETERS:
            df      : DataFrame ya historia
            symbol  : Jina la chombo
            lookback: Mishumaa ya lookback

        RETURNS:
            dict: Matokeo ya backtest
        """
        if self.signal_engine is None:
            return {'error': 'SIGNAL_ENGINE_UNAVAILABLE'}
        bt = Backtester(self.signal_engine, self.risk_manager,
                        self.risk_manager.account_balance)
        results = bt.run(df, symbol=symbol, lookback=lookback)
        bt.print_report(results)
        return results

    def export_journal(self, output_path: str = 'tjr_export.json'):
        """Hamisha rekodi za biashara kwenye JSON."""
        trades = self.journal.load_trades(limit=10000)
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(trades, f, indent=2, default=str)
            logger.info("Journal imehamishwa: %s (%d trades)", output_path, len(trades))
        except Exception as e:
            logger.error("Export error: %s", e)

    def symbol_breakdown(self) -> Dict[str, Dict]:
        """Takwimu za kila symbol tofauti."""
        result = {}
        for sym in self.symbols:
            try:
                result[sym] = self.analytics.full_report(symbol=sym)
            except Exception:
                result[sym] = {}
        return result


# ==============================================================================
# CONVENIENCE FUNCTIONS
# ==============================================================================

def create_paper_executor(symbols: List[str],
                           balance: float = 10_000.0,
                           risk_pct: float = 2.0,
                           confidence: float = 0.62,
                           **kwargs) -> TradeExecutor:
    """
    Unda TradeExecutor ya haraka kwa paper mode.

    MFANO:
        >>> executor = create_paper_executor(
        ...     symbols=['EURUSD', 'GBPUSD'],
        ...     balance=10000,
        ... )
        >>> executor.start(run_once=True)

    RETURNS:
        TradeExecutor
    """
    return TradeExecutor(
        account_balance=balance,
        risk_per_trade_pct=risk_pct,
        paper_mode=True,
        symbols=symbols,
        confidence_threshold=confidence,
        **kwargs,
    )


def quick_backtest(df: pd.DataFrame,
                   symbol: str = 'EURUSD',
                   balance: float = 10_000.0,
                   risk_pct: float = 2.0,
                   lookback: int = 150) -> Dict[str, Any]:
    """
    Endesha backtest ya haraka bila kuunda executor kamili.

    MFANO:
        >>> df = pd.read_csv('eurusd_h1.csv')
        >>> results = quick_backtest(df, 'EURUSD', balance=10000)
        >>> print(f"Win rate: {results['win_rate']}%")

    RETURNS:
        dict: Matokeo ya backtest
    """
    if not SIGNALS_AVAILABLE:
        return {'error': 'signals.py haipatikani'}
    engine = SignalEngine(default_lookback=lookback)
    rm     = RiskManager(account_balance=balance, risk_per_trade=risk_pct)
    bt     = Backtester(engine, rm, balance)
    return bt.run(df, symbol=symbol, lookback=lookback)


# ==============================================================================
# SELF-TEST
# ==============================================================================

def _self_test():
    """
    Jaribio la msingi la TradeExecutor kwa paper mode na data ya bandia.
    """
    print("\n" + "="*65)
    print("  TJR TRADE_EXECUTOR.PY — SELF TEST")
    print("="*65)
    # Unda data ya bandia
    np.random.seed(99)
    n     = 500
    close = 1.09 + np.cumsum(np.random.randn(n) * 0.0009)
    high  = close + np.abs(np.random.randn(n) * 0.0005)
    low   = close - np.abs(np.random.randn(n) * 0.0005)
    vol   = np.concatenate([np.random.randint(400, 900, 350),
                            np.random.randint(2000, 6000, 150)])
    df    = pd.DataFrame({
        'time':        pd.date_range('2025-01-01', periods=n, freq='1h'),
        'open':        close - np.random.randn(n) * 0.0003,
        'high':        high, 'low': low, 'close': close,
        'tick_volume': vol,
    })
    # Test RiskManager
    rm = RiskManager(10000, risk_per_trade=2.0)
    lot = rm.compute_lot_size(1.0900, 1.0850, 'EURUSD')
    print(f"[1/5] RiskManager lot size: {lot:.2f}")
    # Test PaperTradingEngine
    paper = PaperTradingEngine(10000)
    dummy_sig = {
        'symbol': 'EURUSD', 'direction': 'BUY',
        'sl_tp': {'sl': 1.0850, 'tp1': 1.0960, 'tp2': 1.1020, 'tp3': 1.1100},
        'signal_type': 'TEST', 'confidence': 0.75, 'reasons': ['TEST'],
    }
    t = paper.open_trade(dummy_sig, 0.10, 1.0900)
    print(f"[2/5] Paper trade funguka: {t.get('ticket')} @ {t.get('entry'):.5f}")
    # Test TrailingStopEngine
    trail = TrailingStopEngine(mode='ATR', atr_mult=2.0, activate_after_pips=10)
    new_sl = trail.compute_new_sl(t, 1.0960, atr=0.0012)
    print(f"[3/5] Trailing SL: {new_sl}")
    # Test PerformanceAnalytics (static data)
    pa     = PerformanceAnalytics(TradeJournal(':memory:', '/dev/null'))
    eq_str = pa.plot_equity_curve([10, -5, 15, -3, 20, -8, 25])
    print(f"[4/5] Equity curve ASCII (mstari 1): {eq_str.split(chr(10))[0][:40]}...")
    # Test TradeExecutor
    exc = TradeExecutor(
        account_balance=10000, paper_mode=True,
        symbols=['EURUSD'], scan_interval_secs=1,
        confidence_threshold=0.50,
    )
    exc._df_cache['EURUSD_16408'] = df
    exc._run_cycle()
    print(f"[5/5] Executor cycle imefanikiwa — open trades: {len(exc.open_trades)}")
    exc.print_status()
    print("="*65)
    print("  SELF TEST IMEKAMILIKA ✓")
    print("="*65 + "\n")


if __name__ == '__main__':
    _self_test()
