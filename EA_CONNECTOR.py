#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║   🔌 NANOBOT AI — EA_CONNECTOR.PY v1.0.0                                    ║
║   Real-Time Position Manager: Python AI ↔ EA Robot (MT5/MT4)                ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  KAZI YA FAILI HII:                                                          ║
║  ─────────────────                                                           ║
║  EA_CONNECTOR.py ni daraja la mwisho — inaunganisha TRADE_EXECUTOR.py        ║
║  na bridge, ikisimamia positions zote zilizo wazi kwa wakati halisi.         ║
║                                                                              ║
║  Tofauti na BRIDGE_CLIENT:                                                   ║
║  BRIDGE_CLIENT  → interface ya kutuma signals mpya                           ║
║  EA_CONNECTOR   → usimamizi wa positions zilizofunguliwa tayari              ║
║                                                                              ║
║  VIPENGELE VIKUU:                                                            ║
║  ─────────────────                                                           ║
║  1. PositionTracker    — Fuatilia positions zote kwa akaunti zote            ║
║  2. TrailingStopEngine — Trailing stop ya akili (ATR + Structure)            ║
║  3. BreakevenEngine    — Sogeza SL → Entry + buffer otomatiki                ║
║  4. PartialCloseEngine — Funga sehemu kwa TP1, TP2 otomatiki               ║
║  5. DailyLossGuard     — Simamisha biashara kama DD imefikiwa                ║
║  6. SpreadMonitor      — Angalia spread kila wakati                          ║
║  7. EAConnector        — Mkurugenzi mkuu anayeunganisha vyote                ║
║  8. PositionSync       — Sync positions kati ya Python na EA                 ║
║                                                                              ║
║  CYCLE YA KUFANYA KAZI (kila sekunde 1):                                    ║
║  ──────────────────────────────────────                                      ║
║  1. Pokea bei za sasa kutoka EA (ticks)                                      ║
║  2. Angalia kila position iliyofunguliwa                                     ║
║  3. Angalia kama TP1 imefikiwa → Funga 50%, sogeza SL → BE                  ║
║  4. Angalia kama TP2 imefikiwa → Funga 30% iliyobaki                        ║
║  5. Sasisha trailing stop kwa ATR                                            ║
║  6. Angalia kama SL imefikiwa → Hifadhi data kwa learning                   ║
║  7. Angalia daily loss limit → Simama kama imefikiwa                        ║
║  8. Tuma taarifa kwa Telegram kwa events muhimu                             ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""
from __future__ import annotations

import json
import logging
import math
import os
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union

# ── Bridge imports ─────────────────────────────────────────────────────────────
try:
    from BRIDGE_SERVER import (
        AccountID, ACCOUNT_PORTS, TickData, OHLCVBar,
        TradeCommand, TradeResult, AccountSnapshot, BridgeState,
    )
    from BRIDGE_CLIENT import (
        BridgeClient, SignalPacket, ExecutionRecord,
        get_client, init_client,
    )
    _BRIDGE_OK = True
except ImportError:
    _BRIDGE_OK = False

# ── CONFIG ─────────────────────────────────────────────────────────────────────
try:
    import CONFIG as cfg
    _CFG = True
except ImportError:
    _CFG = False

# =============================================================================
# LOGGER
# =============================================================================

logger = logging.getLogger("NanoBot_EAConnector")
if not logger.handlers:
    _fmt = logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
        "%Y-%m-%d %H:%M:%S"
    )
    _sh = logging.StreamHandler()
    _sh.setFormatter(_fmt)
    logger.addHandler(_sh)
    try:
        _fh = logging.FileHandler("ea_connector.log", encoding="utf-8")
        _fh.setFormatter(_fmt)
        logger.addHandler(_fh)
    except Exception:
        pass
logger.setLevel(
    logging.DEBUG if os.getenv("NANOBOT_DEBUG") else logging.INFO
)

# =============================================================================
# SEHEMU 1 ║ ENUMS NA CONSTANTS
# =============================================================================

class PositionStatus(Enum):
    OPEN            = "OPEN"
    BREAKEVEN       = "BREAKEVEN"    # SL imesogezwa → entry
    PARTIAL_TP1     = "PARTIAL_TP1"  # 50% imefungwa kwa TP1
    PARTIAL_TP2     = "PARTIAL_TP2"  # 80% imefungwa kwa TP2
    CLOSING         = "CLOSING"      # Inasubiri kufungwa
    CLOSED_TP       = "CLOSED_TP"    # Imefungwa kwa TP
    CLOSED_SL       = "CLOSED_SL"    # Imefungwa kwa SL
    CLOSED_MANUAL   = "CLOSED_MANUAL"
    CLOSED_TRAILING = "CLOSED_TRAILING"
    UNKNOWN         = "UNKNOWN"


class TrailingMethod(Enum):
    ATR             = "ATR"          # Trailing kwa ATR × multiplier
    FIXED_PIPS      = "FIXED_PIPS"   # Trailing kwa pips maalum
    STRUCTURE       = "STRUCTURE"    # Trailing kwa swing low/high
    HYBRID          = "HYBRID"       # ATR + Structure pamoja


class CloseReason(Enum):
    TP1_HIT         = "TP1_HIT"
    TP2_HIT         = "TP2_HIT"
    TP3_HIT         = "TP3_HIT"
    SL_HIT          = "SL_HIT"
    TRAILING_STOP   = "TRAILING_STOP"
    BREAKEVEN_HIT   = "BREAKEVEN_HIT"
    DAILY_LOSS      = "DAILY_LOSS"
    MANUAL          = "MANUAL"
    EMERGENCY       = "EMERGENCY"
    OPPOSITE_SIGNAL = "OPPOSITE_SIGNAL"
    TIME_LIMIT      = "TIME_LIMIT"
    SPREAD_SPIKE    = "SPREAD_SPIKE"


# Monitor interval
MONITOR_INTERVAL_SEC    : float = 1.0
POSITION_SYNC_INTERVAL  : float = 30.0   # Sync positions kila sekunde 30
PRICE_STALE_SEC         : float = 10.0   # Bei ya zamani kuliko hii = tatizo
MAX_SPREAD_MULT         : float = 3.0    # Max spread × typical = block
MAX_HOLD_HOURS          : Dict[str, float] = {
    "SCALPING"   : 4.0,
    "INTRADAY"   : 24.0,
    "SWING"      : 168.0,
    "LONG"       : 720.0,
}

# =============================================================================
# SEHEMU 2 ║ DATA STRUCTURES
# =============================================================================

@dataclass
class LivePosition:
    """
    Position moja iliyo wazi — inafuatiliwa na PositionTracker.
    Inajumuisha taarifa zote za trade pamoja na AI metadata.
    """
    # ── Taarifa za MT5 ────────────────────────────────────────────────────────
    ticket          : int
    symbol          : str
    direction       : str           # BUY | SELL
    lot_size        : float
    entry_price     : float
    current_price   : float = 0.0
    sl              : float = 0.0
    tp1             : float = 0.0
    tp2             : float = 0.0
    tp3             : float = 0.0
    magic           : int   = 0
    comment         : str   = ""
    account_id      : str   = ""
    open_time       : float = field(default_factory=time.time)

    # ── P&L ───────────────────────────────────────────────────────────────────
    pnl_pips        : float = 0.0
    pnl_usd         : float = 0.0
    floating_pnl    : float = 0.0
    max_profit_pips : float = 0.0   # Peak profit tangu kufungua
    max_drawdown_pips: float = 0.0  # Worst point tangu kufungua

    # ── Status ────────────────────────────────────────────────────────────────
    status          : PositionStatus = PositionStatus.OPEN
    initial_sl      : float = 0.0   # SL ya awali (kwa comparison)
    initial_lot     : float = 0.0   # Lot ya awali kabla ya partial close
    remaining_lot   : float = 0.0   # Lot iliyobaki

    # ── Breakeven ─────────────────────────────────────────────────────────────
    breakeven_moved : bool  = False
    breakeven_time  : float = 0.0

    # ── Partial Close ─────────────────────────────────────────────────────────
    tp1_closed      : bool  = False
    tp2_closed      : bool  = False
    tp1_close_time  : float = 0.0
    tp1_close_pnl   : float = 0.0
    tp2_close_time  : float = 0.0
    tp2_close_pnl   : float = 0.0

    # ── Trailing ──────────────────────────────────────────────────────────────
    trailing_active : bool  = False
    trailing_sl     : float = 0.0   # SL ya trailing ya sasa
    trailing_updates: int   = 0

    # ── AI Metadata ───────────────────────────────────────────────────────────
    signal_id       : str   = ""
    signal_score    : float = 0.0
    confidence      : float = 0.0
    timeframe       : str   = "H1"
    session         : str   = ""
    mode            : str   = "INTRADAY"
    htf_bias        : str   = "NEUTRAL"
    reasons         : List[str] = field(default_factory=list)

    # ── ATR ───────────────────────────────────────────────────────────────────
    atr_at_entry    : float = 0.0
    current_atr     : float = 0.0

    def __post_init__(self):
        if self.initial_sl   == 0.0: self.initial_sl    = self.sl
        if self.initial_lot  == 0.0: self.initial_lot   = self.lot_size
        if self.remaining_lot == 0.0: self.remaining_lot = self.lot_size

    @property
    def pip_size(self) -> float:
        """Pata pip size ya symbol."""
        if _CFG:
            try:
                return float(
                    getattr(cfg, "ALL_SYMBOLS", {})
                    .get(self.symbol, {})
                    .get("pip_size", 0.0001)
                )
            except Exception:
                pass
        defaults = {
            "XAUUSDm": 0.1, "XAUUSD": 0.1,
            "EURUSDm": 0.0001, "EURUSD": 0.0001,
            "GBPUSDm": 0.0001, "GBPUSD": 0.0001,
            "USDJPYm": 0.01,   "USDJPY": 0.01,
            "BTCUSDm": 1.0,    "BTCUSD": 1.0,
            "USTECHm": 1.0,    "US30m":  1.0,
        }
        return defaults.get(self.symbol, 0.0001)

    @property
    def pip_value(self) -> float:
        """Pip value kwa lot ya sasa."""
        if _CFG:
            try:
                base = float(
                    getattr(cfg, "ALL_SYMBOLS", {})
                    .get(self.symbol, {})
                    .get("pip_value_lot1", 10.0)
                )
                return base * self.remaining_lot
            except Exception:
                pass
        return 10.0 * self.remaining_lot

    @property
    def current_pips(self) -> float:
        """Pips za sasa (positive = profit)."""
        if self.current_price <= 0 or self.entry_price <= 0:
            return 0.0
        diff = (
            self.current_price - self.entry_price
            if self.direction == "BUY"
            else self.entry_price - self.current_price
        )
        ps = self.pip_size
        return diff / ps if ps > 0 else 0.0

    @property
    def sl_distance_pips(self) -> float:
        """Umbali wa SL kwa pips."""
        ps = self.pip_size
        return abs(self.entry_price - self.sl) / ps if ps > 0 else 0.0

    @property
    def tp1_distance_pips(self) -> float:
        ps = self.pip_size
        return abs(self.tp1 - self.entry_price) / ps if ps > 0 else 0.0

    @property
    def hold_time_hours(self) -> float:
        """Muda wa kushikilia kwa masaa."""
        return (time.time() - self.open_time) / 3600.0

    @property
    def is_in_profit(self) -> bool:
        return self.current_pips > 0

    @property
    def rr_current(self) -> float:
        """R:R ya sasa."""
        sl_d = abs(self.entry_price - self.initial_sl)
        cur_d = abs(self.current_price - self.entry_price)
        return cur_d / sl_d if sl_d > 0 else 0.0

    def update_price(self, price: float) -> None:
        """Sasisha bei ya sasa na P&L."""
        self.current_price = price
        pips = self.current_pips
        self.pnl_pips = pips
        self.pnl_usd  = pips * self.pip_value
        self.floating_pnl = self.pnl_usd

        if pips > self.max_profit_pips:
            self.max_profit_pips = pips
        if pips < -self.max_drawdown_pips:
            self.max_drawdown_pips = abs(pips)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        return d

    @classmethod
    def from_execution_record(
        cls, rec: "ExecutionRecord", ticket: int, fill_price: float
    ) -> "LivePosition":
        """Unda LivePosition kutoka ExecutionRecord."""
        sig = rec.signal_packet or {}
        return cls(
            ticket       = ticket,
            symbol       = rec.symbol,
            direction    = rec.action,
            lot_size     = rec.lot,
            entry_price  = fill_price or rec.entry_price,
            sl           = rec.sl,
            tp1          = rec.tp1,
            magic        = rec.magic,
            account_id   = rec.account_id,
            signal_id    = rec.signal_id,
            signal_score = float(sig.get("signal_score", 0)),
            confidence   = float(sig.get("confidence", 0)),
            timeframe    = str(sig.get("timeframe", "H1")),
            session      = str(sig.get("session", "")),
            mode         = str(sig.get("mode", "INTRADAY")),
        )


@dataclass
class PositionSummary:
    """Muhtasari wa positions zote kwa wakati mmoja."""
    timestamp       : float = field(default_factory=time.time)
    total_positions : int   = 0
    total_lot       : float = 0.0
    total_pnl_usd   : float = 0.0
    total_pnl_pips  : float = 0.0
    winning_count   : int   = 0
    losing_count    : int   = 0
    breakeven_count : int   = 0
    by_symbol       : Dict[str, int]   = field(default_factory=dict)
    by_direction    : Dict[str, int]   = field(default_factory=dict)
    by_account      : Dict[str, int]   = field(default_factory=dict)
    max_single_loss : float = 0.0
    max_single_profit: float = 0.0


@dataclass
class DayStats:
    """Takwimu za siku ya biashara."""
    date            : str   = ""
    start_balance   : float = 0.0
    current_balance : float = 0.0
    realized_pnl    : float = 0.0
    floating_pnl    : float = 0.0
    total_trades    : int   = 0
    winning_trades  : int   = 0
    losing_trades   : int   = 0
    max_drawdown    : float = 0.0
    peak_equity     : float = 0.0
    loss_limit_hit  : bool  = False

    @property
    def daily_pnl_pct(self) -> float:
        if self.start_balance <= 0:
            return 0.0
        return (self.realized_pnl + self.floating_pnl) / self.start_balance

    @property
    def win_rate(self) -> float:
        total = self.winning_trades + self.losing_trades
        return self.winning_trades / total if total > 0 else 0.0

    @property
    def is_loss_limit_approaching(self) -> bool:
        """Angalia kama tuko karibu na loss limit (80% ya limit)."""
        if _CFG:
            limit = getattr(
                cfg, "RISK_CONFIG", {}
            ).get("MAX_DAILY_LOSS_PCT", 0.05)
            return abs(self.daily_pnl_pct) > limit * 0.80
        return False


# =============================================================================
# SEHEMU 3 ║ POSITION TRACKER
# =============================================================================

class PositionTracker:
    """
    Fuatilia positions zote zilizo wazi kwa akaunti zote.

    Inajumuisha:
    - Hifadhi ya positions zote (by ticket)
    - Sasisha bei ya sasa kwa kila position
    - Index ya haraka kwa symbol na account
    - Duplicate detection (zuia positions mbili kwa symbol moja)
    """

    def __init__(self):
        self._positions  : Dict[int, LivePosition] = {}   # ticket → position
        self._by_symbol  : Dict[str, Set[int]]     = defaultdict(set)
        self._by_account : Dict[str, Set[int]]     = defaultdict(set)
        self._by_magic   : Dict[int, Set[int]]     = defaultdict(set)
        self._closed     : deque = deque(maxlen=500)
        self._lock       = threading.RLock()
        self._stats      = {
            "total_opened" : 0,
            "total_closed" : 0,
            "total_pnl"    : 0.0,
        }

    def add(self, pos: LivePosition) -> bool:
        """Ongeza position mpya."""
        with self._lock:
            if pos.ticket in self._positions:
                logger.debug("Position #%d tayari ipo", pos.ticket)
                return False
            self._positions[pos.ticket] = pos
            self._by_symbol[pos.symbol].add(pos.ticket)
            self._by_account[pos.account_id].add(pos.ticket)
            self._by_magic[pos.magic].add(pos.ticket)
            self._stats["total_opened"] += 1
            logger.info(
                "📋 Position tracked: #%d %s %s %.3f lot | "
                "entry=%.5f SL=%.5f TP=%.5f",
                pos.ticket, pos.direction, pos.symbol, pos.lot_size,
                pos.entry_price, pos.sl, pos.tp1,
            )
            return True

    def remove(self, ticket: int, reason: CloseReason,
               final_pnl: float = 0.0) -> Optional[LivePosition]:
        """Ondoa position iliyofungwa."""
        with self._lock:
            pos = self._positions.pop(ticket, None)
            if pos is None:
                return None
            self._by_symbol[pos.symbol].discard(ticket)
            self._by_account[pos.account_id].discard(ticket)
            self._by_magic[pos.magic].discard(ticket)
            pos.pnl_usd = final_pnl
            pos.status  = self._reason_to_status(reason)
            self._closed.append(pos)
            self._stats["total_closed"] += 1
            self._stats["total_pnl"]    += final_pnl
            logger.info(
                "🔒 Position closed: #%d %s %s | reason=%s pnl=%.2f",
                ticket, pos.direction, pos.symbol,
                reason.value, final_pnl,
            )
            return pos

    def get(self, ticket: int) -> Optional[LivePosition]:
        with self._lock:
            return self._positions.get(ticket)

    def get_all(self) -> List[LivePosition]:
        with self._lock:
            return list(self._positions.values())

    def get_by_symbol(self, symbol: str) -> List[LivePosition]:
        with self._lock:
            tickets = self._by_symbol.get(symbol, set()).copy()
            return [self._positions[t] for t in tickets
                    if t in self._positions]

    def get_by_account(self, account_id: str) -> List[LivePosition]:
        with self._lock:
            tickets = self._by_account.get(account_id, set()).copy()
            return [self._positions[t] for t in tickets
                    if t in self._positions]

    def get_by_direction(self, direction: str) -> List[LivePosition]:
        with self._lock:
            return [
                p for p in self._positions.values()
                if p.direction == direction
            ]

    def update_price(self, symbol: str, price: float) -> None:
        """Sasisha bei ya sasa kwa positions zote za symbol."""
        with self._lock:
            for ticket in self._by_symbol.get(symbol, set()):
                pos = self._positions.get(ticket)
                if pos:
                    pos.update_price(price)

    def count(self, symbol: str = "", account_id: str = "") -> int:
        """Hesabu positions — kwa symbol, account, au zote."""
        with self._lock:
            if symbol:
                return len(self._by_symbol.get(symbol, set()))
            if account_id:
                return len(self._by_account.get(account_id, set()))
            return len(self._positions)

    def has_position(self, symbol: str, direction: str = "") -> bool:
        """Angalia kama kuna position ya symbol (na direction ikiwa imetajwa)."""
        positions = self.get_by_symbol(symbol)
        if not direction:
            return len(positions) > 0
        return any(p.direction == direction for p in positions)

    def get_summary(self) -> PositionSummary:
        """Pata muhtasari wa positions zote."""
        with self._lock:
            positions = list(self._positions.values())
        summary = PositionSummary(
            total_positions = len(positions),
            total_lot       = sum(p.remaining_lot for p in positions),
            total_pnl_usd   = sum(p.pnl_usd for p in positions),
            total_pnl_pips  = sum(p.pnl_pips for p in positions),
            winning_count   = sum(1 for p in positions if p.pnl_usd > 0),
            losing_count    = sum(1 for p in positions if p.pnl_usd < 0),
            breakeven_count = sum(1 for p in positions
                                  if p.status == PositionStatus.BREAKEVEN),
        )
        for p in positions:
            summary.by_symbol[p.symbol]      = \
                summary.by_symbol.get(p.symbol, 0) + 1
            summary.by_direction[p.direction] = \
                summary.by_direction.get(p.direction, 0) + 1
            summary.by_account[p.account_id] = \
                summary.by_account.get(p.account_id, 0) + 1
            if p.pnl_usd < summary.max_single_loss:
                summary.max_single_loss = p.pnl_usd
            if p.pnl_usd > summary.max_single_profit:
                summary.max_single_profit = p.pnl_usd
        return summary

    def get_recent_closed(self, n: int = 20) -> List[LivePosition]:
        """Pata positions zilizofungwa hivi karibuni."""
        return list(self._closed)[-n:]

    def get_stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                **self._stats,
                "open"    : len(self._positions),
                "closed"  : len(self._closed),
            }

    @staticmethod
    def _reason_to_status(reason: CloseReason) -> PositionStatus:
        mapping = {
            CloseReason.TP1_HIT        : PositionStatus.CLOSED_TP,
            CloseReason.TP2_HIT        : PositionStatus.CLOSED_TP,
            CloseReason.TP3_HIT        : PositionStatus.CLOSED_TP,
            CloseReason.SL_HIT         : PositionStatus.CLOSED_SL,
            CloseReason.TRAILING_STOP  : PositionStatus.CLOSED_TRAILING,
            CloseReason.MANUAL         : PositionStatus.CLOSED_MANUAL,
            CloseReason.EMERGENCY      : PositionStatus.CLOSED_MANUAL,
        }
        return mapping.get(reason, PositionStatus.CLOSED_MANUAL)


# =============================================================================
# SEHEMU 4 ║ TRAILING STOP ENGINE
# =============================================================================

class TrailingStopEngine:
    """
    Injini ya trailing stop ya akili.

    Methods zinazotumika:
    ATR    : SL inasogezwa kwa ATR × multiplier baada ya profit ya kutosha
    FIXED  : SL inasogezwa kwa pips maalum
    HYBRID : ATR + Structure — inachagua njia bora kwa hali ya soko

    Kanuni:
    - Trailing haianza hadi faida ya activation_pips imefikiwa
    - SL haiwezi kurudi nyuma (inasogea mwelekeo mmoja tu)
    - Kwa BUY: SL inasogea juu tu
    - Kwa SELL: SL inasogea chini tu
    """

    def __init__(
        self,
        method           : TrailingMethod = TrailingMethod.HYBRID,
        activation_pips  : float = 30.0,   # Anza trailing baada ya pips hizi
        atr_multiplier   : float = 0.8,
        fixed_pips       : float = 50.0,
        min_move_pips    : float = 5.0,    # Sogeza tu kama > pips hizi
    ):
        self.method          = method
        self.activation_pips = activation_pips
        self.atr_multiplier  = atr_multiplier
        self.fixed_pips      = fixed_pips
        self.min_move_pips   = min_move_pips

    def should_trail(self, pos: LivePosition) -> bool:
        """Angalia kama trailing inapaswa kuanza."""
        # Inahitaji faida ya kutosha kwanza
        return pos.current_pips >= self.activation_pips

    def calculate_new_sl(
        self,
        pos         : LivePosition,
        current_atr : float = 0.0,
    ) -> Optional[float]:
        """
        Hesabu SL mpya kwa trailing.

        Returns None kama SL haihitaji kusogezwa.
        """
        if not self.should_trail(pos):
            return None

        price    = pos.current_price
        pip_size = pos.pip_size

        if self.method == TrailingMethod.ATR:
            new_sl = self._atr_trail(pos, price, current_atr, pip_size)
        elif self.method == TrailingMethod.FIXED_PIPS:
            new_sl = self._fixed_trail(pos, price, pip_size)
        elif self.method == TrailingMethod.HYBRID:
            new_sl = self._hybrid_trail(pos, price, current_atr, pip_size)
        else:
            new_sl = self._atr_trail(pos, price, current_atr, pip_size)

        if new_sl is None:
            return None

        # Angalia kama SL inasogea kwa mwelekeo sahihi
        current_sl = pos.trailing_sl or pos.sl
        min_move   = self.min_move_pips * pip_size

        if pos.direction == "BUY":
            # SL lazima isogee JUU tu — na kwa umbali wa kutosha
            if new_sl > current_sl + min_move:
                return round(new_sl, 8)
        else:  # SELL
            # SL lazima isogee CHINI tu
            if new_sl < current_sl - min_move:
                return round(new_sl, 8)

        return None

    def _atr_trail(
        self, pos: LivePosition, price: float,
        atr: float, pip_size: float
    ) -> float:
        """Trailing kwa ATR × multiplier."""
        if atr <= 0:
            atr = self._estimate_atr(pos)
        trail_dist = atr * self.atr_multiplier

        if pos.direction == "BUY":
            return price - trail_dist
        else:
            return price + trail_dist

    def _fixed_trail(
        self, pos: LivePosition, price: float, pip_size: float
    ) -> float:
        """Trailing kwa pips maalum."""
        trail_dist = self.fixed_pips * pip_size
        if pos.direction == "BUY":
            return price - trail_dist
        else:
            return price + trail_dist

    def _hybrid_trail(
        self, pos: LivePosition, price: float,
        atr: float, pip_size: float
    ) -> float:
        """
        Hybrid: Tumia ATR kama inapatikana, fixed kama backup.
        Pia zingatia maximum pips (usiondoe faida yote).
        """
        if atr > 0:
            new_sl = self._atr_trail(pos, price, atr, pip_size)
        else:
            new_sl = self._fixed_trail(pos, price, pip_size)

        # Hakikisha SL inabaki ndani ya faida ya kutosha
        min_profit_pips = 10.0
        if pos.direction == "BUY":
            min_sl = pos.entry_price + (min_profit_pips * pip_size)
            if pos.status == PositionStatus.BREAKEVEN:
                # Baada ya BE, SL lazima ibaki juu ya entry
                new_sl = max(new_sl, min_sl)
        else:
            max_sl = pos.entry_price - (min_profit_pips * pip_size)
            if pos.status == PositionStatus.BREAKEVEN:
                new_sl = min(new_sl, max_sl)

        return new_sl

    @staticmethod
    def _estimate_atr(pos: LivePosition) -> float:
        """Kadiria ATR kutoka history ya position kama hakuna data."""
        if pos.atr_at_entry > 0:
            return pos.atr_at_entry
        # Fallback: tumia sl_distance / 1.5 kama ATR approximation
        sl_dist = abs(pos.entry_price - pos.initial_sl)
        return sl_dist / 1.5 if sl_dist > 0 else pos.pip_size * 50


# =============================================================================
# SEHEMU 5 ║ BREAKEVEN ENGINE
# =============================================================================

class BreakevenEngine:
    """
    Sogeza SL → Entry (+ buffer) otomatiki baada ya faida ya kutosha.

    Kanuni:
    - Baada ya faida ya breakeven_pips, SL inasogezwa → entry + buffer
    - Hii inalinda capital — trade haiwezi kugeuka hasara
    - Inafanya kazi MARA MOJA tu kwa kila position
    """

    def __init__(
        self,
        activation_pips : float = 50.0,   # Anza BE baada ya pips hizi
        buffer_pips     : float = 3.0,    # Buffer juu ya entry (inaweza kuwa kidogo positive)
        use_atr_based   : bool  = True,   # Tumia ATR kwa activation threshold
        atr_multiplier  : float = 0.5,    # Activation = ATR × 0.5
    ):
        self.activation_pips = activation_pips
        self.buffer_pips     = buffer_pips
        self.use_atr_based   = use_atr_based
        self.atr_multiplier  = atr_multiplier

    def should_move(self, pos: LivePosition) -> bool:
        """Angalia kama BE inapaswa kusogezwa."""
        if pos.breakeven_moved:
            return False
        if pos.status not in (PositionStatus.OPEN, PositionStatus.PARTIAL_TP1):
            return False

        # Hesabu activation threshold
        if self.use_atr_based and pos.current_atr > 0:
            threshold_price = pos.current_atr * self.atr_multiplier
            threshold_pips  = threshold_price / pos.pip_size
            activation = max(self.activation_pips, threshold_pips * 0.5)
        else:
            activation = self.activation_pips

        return pos.current_pips >= activation

    def calculate_be_sl(self, pos: LivePosition) -> float:
        """Hesabu SL ya Breakeven."""
        buffer = self.buffer_pips * pos.pip_size
        if pos.direction == "BUY":
            return pos.entry_price + buffer
        else:
            return pos.entry_price - buffer


# =============================================================================
# SEHEMU 6 ║ PARTIAL CLOSE ENGINE
# =============================================================================

class PartialCloseEngine:
    """
    Funga sehemu ya position kwa TP1 na TP2.

    Kanuni ya default:
    - TP1 imefikiwa → Funga 50% ya position, sogeza SL → BE
    - TP2 imefikiwa → Funga 50% ya iliyobaki (30% ya position yote)
    - 20% inabaki kwa TP3 au trailing
    """

    def __init__(
        self,
        tp1_close_pct   : float = 0.50,  # Funga 50% kwa TP1
        tp2_close_pct   : float = 0.50,  # Funga 50% ya iliyobaki kwa TP2
        move_be_at_tp1  : bool  = True,  # Sogeza SL → BE baada ya TP1
        enabled         : bool  = True,
    ):
        self.tp1_close_pct  = tp1_close_pct
        self.tp2_close_pct  = tp2_close_pct
        self.move_be_at_tp1 = move_be_at_tp1
        self.enabled        = enabled

    def check_tp1(self, pos: LivePosition) -> bool:
        """Angalia kama TP1 imefikiwa na partial close inahitajika."""
        if not self.enabled or pos.tp1_closed or pos.tp1 <= 0:
            return False

        price = pos.current_price
        if pos.direction == "BUY":
            return price >= pos.tp1
        else:
            return price <= pos.tp1

    def check_tp2(self, pos: LivePosition) -> bool:
        """Angalia kama TP2 imefikiwa."""
        if not self.enabled or pos.tp2_closed or pos.tp2 <= 0:
            return False
        if not pos.tp1_closed:
            return False  # TP1 lazima kwanza

        price = pos.current_price
        if pos.direction == "BUY":
            return price >= pos.tp2
        else:
            return price <= pos.tp2

    def get_close_lot(self, pos: LivePosition, tp_level: int = 1) -> float:
        """Hesabu lot ya kufunga kwa TP level."""
        if tp_level == 1:
            lot = pos.remaining_lot * self.tp1_close_pct
        else:
            lot = pos.remaining_lot * self.tp2_close_pct

        # Round down kwa lot step
        lot_step = self._get_lot_step(pos.symbol)
        if lot_step > 0:
            lot = math.floor(lot / lot_step) * lot_step

        return max(lot_step, round(lot, 3))

    @staticmethod
    def _get_lot_step(symbol: str) -> float:
        if _CFG:
            try:
                return float(
                    getattr(cfg, "ALL_SYMBOLS", {})
                    .get(symbol, {})
                    .get("lot_step", 0.001)
                )
            except Exception:
                pass
        return 0.001


# =============================================================================
# SEHEMU 7 ║ DAILY LOSS GUARD
# =============================================================================

class DailyLossGuard:
    """
    Simamisha biashara yote kama daily loss limit imefikiwa.

    Tabaka za ulinzi:
    - WARNING (80% ya limit)  : Punguza lot size
    - ALERT (90% ya limit)    : Tuma arifa ya dharura
    - STOP (100% ya limit)    : Simama biashara ZOTE, funga positions
    """

    def __init__(
        self,
        max_daily_loss_pct  : float = 0.05,   # 5% ya balance
        warning_pct         : float = 0.80,   # 80% ya limit = warning
        alert_pct           : float = 0.90,   # 90% ya limit = alert
        auto_close_on_limit : bool  = True,
    ):
        self.max_loss_pct       = max_daily_loss_pct
        self.warning_pct        = warning_pct
        self.alert_pct          = alert_pct
        self.auto_close         = auto_close_on_limit
        self._day_stats         = DayStats()
        self._lock              = threading.Lock()
        self._stopped_today     = False
        self._last_reset_date   = ""

    def update(
        self,
        realized_pnl  : float,
        floating_pnl  : float,
        balance       : float,
        equity        : float,
    ) -> Tuple[str, float]:
        """
        Sasisha stats na rudisha hali.

        Returns: (status, loss_pct)
        status: "OK" | "WARNING" | "ALERT" | "STOP"
        """
        with self._lock:
            # Reset kwa siku mpya
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            if today != self._last_reset_date:
                self._reset_day(balance)
                self._last_reset_date = today

            self._day_stats.realized_pnl    = realized_pnl
            self._day_stats.floating_pnl    = floating_pnl
            self._day_stats.current_balance = balance
            if equity > self._day_stats.peak_equity:
                self._day_stats.peak_equity = equity

            total_loss = abs(min(0.0,
                realized_pnl + floating_pnl))
            loss_pct   = total_loss / max(
                self._day_stats.start_balance, 1.0
            )

            # Update max drawdown
            dd = 1.0 - (equity / max(self._day_stats.peak_equity, 1.0))
            if dd > self._day_stats.max_drawdown:
                self._day_stats.max_drawdown = dd

            limit    = self.max_loss_pct
            if self._stopped_today or loss_pct >= limit:
                self._stopped_today = True
                self._day_stats.loss_limit_hit = True
                return "STOP", loss_pct
            elif loss_pct >= limit * self.alert_pct:
                return "ALERT", loss_pct
            elif loss_pct >= limit * self.warning_pct:
                return "WARNING", loss_pct

            return "OK", loss_pct

    def record_trade(self, pnl: float, won: bool) -> None:
        with self._lock:
            self._day_stats.total_trades += 1
            self._day_stats.realized_pnl += pnl
            if won:
                self._day_stats.winning_trades += 1
            else:
                self._day_stats.losing_trades += 1

    def is_stopped(self) -> bool:
        return self._stopped_today

    def get_day_stats(self) -> DayStats:
        with self._lock:
            return self._day_stats

    def _reset_day(self, balance: float) -> None:
        """Reset kwa siku mpya."""
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self._day_stats = DayStats(
            date          = date,
            start_balance = balance,
            current_balance = balance,
            peak_equity   = balance,
        )
        self._stopped_today = False
        logger.info("DailyLossGuard reset kwa siku mpya: %s (balance=$%.2f)",
                    date, balance)


# =============================================================================
# SEHEMU 8 ║ SPREAD MONITOR
# =============================================================================

class SpreadMonitor:
    """
    Angalia spread kila wakati na fuatilia anomalies.

    Inazuia signals mpya na inaweza kufunga positions
    kama spread inazidi mipaka inayokubalika.
    """

    def __init__(
        self,
        max_spread_mult   : float = 3.0,   # Block kama spread > typical × 3
        spike_threshold   : float = 5.0,   # Spike kama spread ≥ typical × 5
        history_size      : int   = 100,
    ):
        self.max_mult      = max_spread_mult
        self.spike_mult    = spike_threshold
        self._history      : Dict[str, deque] = defaultdict(
            lambda: deque(maxlen=history_size)
        )
        self._lock         = threading.Lock()

    def record(self, symbol: str, spread_pips: float) -> None:
        """Hifadhi spread observation."""
        with self._lock:
            self._history[symbol].append(spread_pips)

    def is_spread_ok(
        self, symbol: str, current_spread: float
    ) -> Tuple[bool, str]:
        """
        Angalia kama spread iko katika mipaka.

        Returns: (is_ok, reason)
        """
        # Angalia CONFIG kwanza
        if _CFG:
            sym_data   = getattr(cfg, "ALL_SYMBOLS", {}).get(symbol, {})
            max_spread = float(sym_data.get("spread_max", 999.0))
            typ_spread = float(sym_data.get("spread_typical", 2.0))

            if current_spread > max_spread:
                return (
                    False,
                    f"Spread {current_spread:.1f}p > max {max_spread:.1f}p"
                )

            mult = current_spread / typ_spread if typ_spread > 0 else 1.0
            if mult >= self.spike_mult:
                return (
                    False,
                    f"Spread SPIKE! {current_spread:.1f}p = {mult:.1f}× typical"
                )
            if mult >= self.max_mult:
                return (
                    False,
                    f"Spread juu: {current_spread:.1f}p = {mult:.1f}× typical"
                )

        # Angalia history
        with self._lock:
            history = list(self._history.get(symbol, []))

        if len(history) >= 10:
            avg = sum(history) / len(history)
            if avg > 0:
                mult = current_spread / avg
                if mult >= self.spike_mult:
                    return (
                        False,
                        f"Spread spike vs history: {current_spread:.1f}p "
                        f"= {mult:.1f}× average"
                    )

        return True, "OK"

    def get_typical_spread(self, symbol: str) -> float:
        """Pata spread ya kawaida ya symbol."""
        with self._lock:
            history = list(self._history.get(symbol, []))
        if history:
            return sum(sorted(history)[:len(history)//2 + 1]) / \
                   (len(history)//2 + 1)
        if _CFG:
            return float(
                getattr(cfg, "ALL_SYMBOLS", {})
                .get(symbol, {})
                .get("spread_typical", 2.0)
            )
        return 2.0


# =============================================================================
# SEHEMU 9 ║ EA CONNECTOR — MKURUGENZI MKUU
# =============================================================================

class EAConnector:
    """
    ╔═══════════════════════════════════════════════════════════╗
    ║  🔌 EAConnector — Mkurugenzi Mkuu wa Position Management ║
    ╚═══════════════════════════════════════════════════════════╝

    Inaunganisha:
    - BridgeClient    (kwa kutuma commands kwa EA)
    - PositionTracker (kufuatilia positions)
    - TrailingStop    (trailing stop ya akili)
    - BreakevenEngine (sogeza SL → BE)
    - PartialClose    (funga sehemu kwa TP1/TP2)
    - DailyLossGuard  (zuia biashara kama DD imefikiwa)
    - SpreadMonitor   (angalia spread)

    MATUMIZI:
        connector = EAConnector()
        connector.start()

        # Ongeza position mpya (baada ya signal kutumwa na BridgeClient)
        connector.register_position(ticket=12345, pos=live_pos)

        # Loop ya monitoring inafanya kazi otomatiki kwenye thread
        # Simu ya moja kwa moja:
        connector.close_position(12345, "XAUUSDm", reason=CloseReason.MANUAL)
    """

    def __init__(
        self,
        client              : Optional[BridgeClient]   = None,
        trailing_method     : TrailingMethod = TrailingMethod.HYBRID,
        trailing_activation : float = 30.0,
        trailing_atr_mult   : float = 0.8,
        breakeven_pips      : float = 50.0,
        breakeven_buffer    : float = 3.0,
        partial_tp1_pct     : float = 0.50,
        partial_tp2_pct     : float = 0.50,
        max_daily_loss_pct  : float = 0.05,
        monitor_interval    : float = MONITOR_INTERVAL_SEC,
        on_position_opened  : Optional[Callable[[LivePosition], None]] = None,
        on_position_closed  : Optional[Callable[[LivePosition, CloseReason], None]] = None,
        on_breakeven        : Optional[Callable[[LivePosition], None]] = None,
        on_partial_close    : Optional[Callable[[LivePosition, int, float], None]] = None,
        on_trailing_update  : Optional[Callable[[LivePosition, float], None]] = None,
        on_daily_limit      : Optional[Callable[[DayStats], None]] = None,
        on_error            : Optional[Callable[[str], None]] = None,
    ):
        # Override kutoka CONFIG kama inapatikana
        if _CFG:
            rc = getattr(cfg, "RISK_CONFIG", {})
            pc = getattr(cfg, "POSITION_CONFIG", {})
            max_daily_loss_pct  = rc.get("MAX_DAILY_LOSS_PCT",  max_daily_loss_pct)
            trailing_activation = pc.get("TRAILING_ACTIVATION_PIPS", trailing_activation)
            trailing_atr_mult   = pc.get("TRAILING_ATR_MULT",   trailing_atr_mult)
            breakeven_pips      = pc.get("BREAKEVEN_ACTIVATION_PIPS", breakeven_pips)
            breakeven_buffer    = pc.get("BREAKEVEN_BUFFER_PIPS", breakeven_buffer)
            partial_tp1_pct     = pc.get("PARTIAL_CLOSE_PCT_AT_TP1", partial_tp1_pct)
            partial_tp2_pct     = pc.get("PARTIAL_CLOSE_PCT_AT_TP2", partial_tp2_pct)

        # Callbacks
        self._on_opened    = on_position_opened
        self._on_closed    = on_position_closed
        self._on_be        = on_breakeven
        self._on_partial   = on_partial_close
        self._on_trailing  = on_trailing_update
        self._on_daily_lim = on_daily_limit
        self._on_error     = on_error

        # Sub-components
        _gc = get_client if _BRIDGE_OK else lambda: None
        self._client    = client or _gc()
        self._tracker   = PositionTracker()
        self._trailing  = TrailingStopEngine(
            method          = trailing_method,
            activation_pips = trailing_activation,
            atr_multiplier  = trailing_atr_mult,
        )
        self._be        = BreakevenEngine(
            activation_pips = breakeven_pips,
            buffer_pips     = breakeven_buffer,
        )
        self._partial   = PartialCloseEngine(
            tp1_close_pct   = partial_tp1_pct,
            tp2_close_pct   = partial_tp2_pct,
        )
        self._loss_guard = DailyLossGuard(
            max_daily_loss_pct = max_daily_loss_pct,
        )
        self._spread    = SpreadMonitor()

        # Thread control
        self._running          = False
        self._monitor_interval = monitor_interval
        self._monitor_thread   : Optional[threading.Thread] = None
        self._sync_thread      : Optional[threading.Thread] = None
        self._lock             = threading.RLock()

        # ATR cache: symbol → {timeframe: atr_value}
        self._atr_cache: Dict[str, float] = {}
        self._price_cache: Dict[str, float] = {}

        # Stats
        self._stats = {
            "monitor_cycles"   : 0,
            "trailing_updates" : 0,
            "be_moves"         : 0,
            "partial_closes"   : 0,
            "forced_closes"    : 0,
            "errors"           : 0,
            "start_time"       : 0.0,
        }

        logger.info(
            "EAConnector initialized | trailing=%s act=%.0fpips "
            "be=%.0fpips max_dd=%.1f%%",
            trailing_method.value, trailing_activation,
            breakeven_pips, max_daily_loss_pct * 100,
        )

    # ─────────────────────────────────────────────────────────────────────────
    # START / STOP
    # ─────────────────────────────────────────────────────────────────────────

    def start(self) -> None:
        """Anza EAConnector na monitoring threads."""
        with self._lock:
            if self._running:
                return
            self._running = True
            self._stats["start_time"] = time.time()

            # Register callbacks kwa ticks
            if self._client:
                self._client._on_tick_cb  = self._on_tick
                self._client._on_ohlcv_cb = self._on_ohlcv

            # Monitor thread
            self._monitor_thread = threading.Thread(
                target=self._monitor_loop,
                name="EAConnector-Monitor",
                daemon=True,
            )
            self._monitor_thread.start()

            # Position sync thread
            self._sync_thread = threading.Thread(
                target=self._sync_loop,
                name="EAConnector-Sync",
                daemon=True,
            )
            self._sync_thread.start()

            logger.info(
                "✅ EAConnector imeanza (interval=%.1fs)",
                self._monitor_interval
            )

    def stop(self) -> None:
        """Simamisha EAConnector."""
        self._running = False
        logger.info("EAConnector imesimama")

    # ─────────────────────────────────────────────────────────────────────────
    # POSITION REGISTRATION
    # ─────────────────────────────────────────────────────────────────────────

    def register_position(self, pos: LivePosition) -> bool:
        """
        Sajili position mpya baada ya EA kuthibitisha execution.

        Inaitwa na TRADE_EXECUTOR baada ya kupokea confirmation.
        """
        if not pos.ticket:
            logger.warning("Position ina ticket=0 — haiwezi kusajiliwa")
            return False

        ok = self._tracker.add(pos)
        if ok and self._on_opened:
            try:
                self._on_opened(pos)
            except Exception as e:
                logger.debug("on_opened callback error: %s", e)
        return ok

    def register_from_record(
        self, rec: "ExecutionRecord", ticket: int, fill_price: float
    ) -> Optional[LivePosition]:
        """
        Unda na sajili position kutoka ExecutionRecord.
        Inaitwa na TRADE_EXECUTOR baada ya confirmation.
        """
        if not _BRIDGE_OK:
            return None
        pos = LivePosition.from_execution_record(rec, ticket, fill_price)
        ok  = self.register_position(pos)
        return pos if ok else None

    # ─────────────────────────────────────────────────────────────────────────
    # POSITION MANAGEMENT — Manual Commands
    # ─────────────────────────────────────────────────────────────────────────

    def close_position(
        self,
        ticket     : int,
        symbol     : str,
        reason     : CloseReason = CloseReason.MANUAL,
        lot        : float = 0.0,
        account_id : str   = "",
    ) -> bool:
        """Funga position kwa sababu yoyote."""
        pos = self._tracker.get(ticket)
        if not pos:
            logger.warning("Position #%d haipatikani", ticket)
            return False

        if not self._client:
            return False

        ok = self._client.close_position(
            symbol     = symbol or pos.symbol,
            ticket     = ticket,
            lot        = lot or pos.remaining_lot,
            account_id = account_id or pos.account_id,
        )

        if ok:
            final_pnl = pos.pnl_usd
            self._tracker.remove(ticket, reason, final_pnl)
            self._loss_guard.record_trade(
                final_pnl,
                won = final_pnl > 0
            )
            if self._on_closed:
                try:
                    self._on_closed(pos, reason)
                except Exception:
                    pass
            logger.info(
                "🔒 Position closed: #%d %s %s | reason=%s pnl=%.2f",
                ticket, pos.direction, pos.symbol,
                reason.value, final_pnl,
            )

        return ok

    def close_all(
        self,
        symbol     : str = "",
        reason     : CloseReason = CloseReason.EMERGENCY,
        account_id : str = "",
    ) -> int:
        """Funga positions ZOTE — au kwa symbol maalum."""
        positions = (
            self._tracker.get_by_symbol(symbol)
            if symbol else self._tracker.get_all()
        )
        closed = 0
        for pos in positions:
            if account_id and pos.account_id != account_id:
                continue
            if self.close_position(
                pos.ticket, pos.symbol, reason,
                account_id=pos.account_id,
            ):
                closed += 1
        return closed

    def modify_sl(
        self,
        ticket     : int,
        new_sl     : float,
        reason     : str   = "",
        account_id : str   = "",
    ) -> bool:
        """Badilisha SL ya position."""
        pos = self._tracker.get(ticket)
        if not pos or not self._client:
            return False

        ok = self._client.modify_position(
            ticket     = ticket,
            symbol     = pos.symbol,
            new_sl     = new_sl,
            account_id = account_id or pos.account_id,
        )

        if ok:
            old_sl   = pos.sl
            pos.sl   = new_sl
            pos.trailing_sl = new_sl
            pos.trailing_updates += 1
            logger.info(
                "✏️  SL modified: #%d %s %.5f → %.5f (%s)",
                ticket, pos.symbol, old_sl, new_sl, reason or "manual",
            )
            self._stats["trailing_updates"] += 1

        return ok

    # ─────────────────────────────────────────────────────────────────────────
    # MONITOR LOOP — Inafanya kazi kila sekunde
    # ─────────────────────────────────────────────────────────────────────────

    def _monitor_loop(self) -> None:
        """
        Loop kuu ya usimamizi wa positions.
        Inafanya kazi kila MONITOR_INTERVAL sekunde.
        """
        logger.debug("Monitor loop imeanza")
        while self._running:
            try:
                self._run_monitor_cycle()
                self._stats["monitor_cycles"] += 1
            except Exception as e:
                self._stats["errors"] += 1
                logger.error("Monitor cycle error: %s", e)
                if self._on_error:
                    try:
                        self._on_error(str(e))
                    except Exception:
                        pass
            time.sleep(self._monitor_interval)

    def _run_monitor_cycle(self) -> None:
        """Tekeleza mzunguko mmoja wa monitoring."""
        positions = self._tracker.get_all()
        if not positions:
            return

        # 1. Angalia daily loss limit
        account = self._client.get_account() if self._client else None
        if account:
            total_floating = sum(p.pnl_usd for p in positions)
            status, loss_pct = self._loss_guard.update(
                realized_pnl  = self._loss_guard.get_day_stats().realized_pnl,
                floating_pnl  = total_floating,
                balance       = account.balance,
                equity        = account.equity,
            )

            if status == "STOP":
                logger.critical(
                    "🚨 DAILY LOSS LIMIT HIT! loss=%.2f%% — "
                    "Inafunga positions zote!",
                    loss_pct * 100,
                )
                self.close_all(reason=CloseReason.DAILY_LOSS)
                if self._on_daily_lim:
                    self._on_daily_lim(self._loss_guard.get_day_stats())
                return

            elif status in ("WARNING", "ALERT"):
                logger.warning(
                    "⚠️  Daily loss %s: %.2f%% ya %.2f%% limit",
                    status, loss_pct * 100,
                    self._loss_guard.max_loss_pct * 100,
                )

        # 2. Simamisha kama loss guard imewasha
        if self._loss_guard.is_stopped():
            return

        # 3. Angalia kila position
        for pos in positions:
            try:
                self._process_position(pos)
            except Exception as e:
                logger.error(
                    "Position #%d processing error: %s", pos.ticket, e
                )

    def _process_position(self, pos: LivePosition) -> None:
        """Angalia na simamia position moja."""

        # 1. Sasisha bei ya sasa
        current_price = self._price_cache.get(pos.symbol, 0.0)
        if current_price > 0:
            pos.update_price(current_price)
        else:
            # Pata bei kutoka bridge
            if self._client:
                tick = self._client.get_price(pos.symbol, pos.account_id)
                if tick:
                    current_price = (
                        tick.ask if pos.direction == "BUY" else tick.bid
                    )
                    pos.update_price(current_price)
                    self._price_cache[pos.symbol] = current_price

                    # Angalia spread
                    spread_ok, reason = self._spread.is_spread_ok(
                        pos.symbol, tick.spread_pips
                    )
                    if not spread_ok:
                        logger.warning(
                            "Spread tatizo kwa #%d %s: %s",
                            pos.ticket, pos.symbol, reason,
                        )

        if current_price <= 0:
            return

        # Sasisha ATR cache
        pos.current_atr = self._atr_cache.get(pos.symbol, pos.atr_at_entry)

        # 2. Angalia TP1 → Partial Close
        if self._partial.check_tp1(pos):
            self._do_partial_close(pos, tp_level=1)
            return

        # 3. Angalia TP2 → Partial Close
        if self._partial.check_tp2(pos):
            self._do_partial_close(pos, tp_level=2)

        # 4. Sogeza SL → Break Even
        if self._be.should_move(pos):
            self._do_breakeven(pos)

        # 5. Trailing Stop
        new_sl = self._trailing.calculate_new_sl(
            pos, pos.current_atr
        )
        if new_sl is not None:
            self._do_trailing(pos, new_sl)

        # 6. Angalia max hold time
        self._check_max_hold(pos)

    # ─────────────────────────────────────────────────────────────────────────
    # EXECUTION HELPERS
    # ─────────────────────────────────────────────────────────────────────────

    def _do_partial_close(self, pos: LivePosition, tp_level: int) -> None:
        """Tekeleza partial close."""
        close_lot = self._partial.get_close_lot(pos, tp_level)
        if close_lot <= 0:
            return

        if not self._client:
            return

        ok = self._client.close_position(
            symbol     = pos.symbol,
            ticket     = pos.ticket,
            lot        = close_lot,
            account_id = pos.account_id,
        )

        if ok:
            partial_pnl = (pos.pnl_pips * pos.pip_size *
                          close_lot / pos.pip_size
                          if pos.pip_size > 0 else 0)

            if tp_level == 1:
                pos.tp1_closed     = True
                pos.tp1_close_time = time.time()
                pos.tp1_close_pnl  = partial_pnl
                pos.remaining_lot -= close_lot
                pos.status         = PositionStatus.PARTIAL_TP1

                # Sogeza SL → BE baada ya TP1
                if self._partial.move_be_at_tp1:
                    be_sl = self._be.calculate_be_sl(pos)
                    self._do_breakeven(pos, force_sl=be_sl)

            else:
                pos.tp2_closed     = True
                pos.tp2_close_time = time.time()
                pos.tp2_close_pnl  = partial_pnl
                pos.remaining_lot -= close_lot
                pos.status         = PositionStatus.PARTIAL_TP2

            self._stats["partial_closes"] += 1

            logger.info(
                "📊 Partial close TP%d: #%d %s %.3f lot "
                "(%.3f imebaki) pnl≈%.2f",
                tp_level, pos.ticket, pos.symbol,
                close_lot, pos.remaining_lot, partial_pnl,
            )

            if self._on_partial:
                try:
                    self._on_partial(pos, tp_level, close_lot)
                except Exception:
                    pass

    def _do_breakeven(
        self, pos: LivePosition,
        force_sl: Optional[float] = None,
    ) -> None:
        """Sogeza SL → Break Even."""
        if pos.breakeven_moved and not force_sl:
            return

        new_sl = force_sl or self._be.calculate_be_sl(pos)

        # Thibitisha BE ni bora kuliko SL ya sasa
        current_sl = pos.sl
        pip_size   = pos.pip_size

        if pos.direction == "BUY":
            if new_sl <= current_sl:
                return  # BE SL ni mbaya kuliko SL ya sasa
        else:
            if new_sl >= current_sl:
                return

        ok = self.modify_sl(
            ticket     = pos.ticket,
            new_sl     = new_sl,
            reason     = "BREAKEVEN",
            account_id = pos.account_id,
        )

        if ok:
            pos.breakeven_moved = True
            pos.breakeven_time  = time.time()
            pos.status          = PositionStatus.BREAKEVEN
            self._stats["be_moves"] += 1

            logger.info(
                "🔒 Breakeven: #%d %s SL %.5f → %.5f "
                "(+%.1f pips faida imelindwa)",
                pos.ticket, pos.symbol,
                current_sl, new_sl,
                abs(new_sl - pos.entry_price) / pip_size,
            )

            if self._on_be:
                try:
                    self._on_be(pos)
                except Exception:
                    pass

    def _do_trailing(self, pos: LivePosition, new_sl: float) -> None:
        """Sasisha trailing stop."""
        ok = self.modify_sl(
            ticket     = pos.ticket,
            new_sl     = new_sl,
            reason     = "TRAILING",
            account_id = pos.account_id,
        )

        if ok:
            pos.trailing_active  = True
            pos.trailing_sl      = new_sl
            pos.trailing_updates += 1

            if self._on_trailing:
                try:
                    self._on_trailing(pos, new_sl)
                except Exception:
                    pass

    def _check_max_hold(self, pos: LivePosition) -> None:
        """Funga position kama imeshikiliwa muda mrefu sana."""
        max_hours = MAX_HOLD_HOURS.get(pos.mode, 24.0)
        if pos.hold_time_hours >= max_hours:
            logger.warning(
                "⏰ Max hold time reached: #%d %s "
                "(%.1fh >= %.1fh limit)",
                pos.ticket, pos.symbol,
                pos.hold_time_hours, max_hours,
            )
            self.close_position(
                pos.ticket, pos.symbol,
                reason     = CloseReason.TIME_LIMIT,
                account_id = pos.account_id,
            )

    # ─────────────────────────────────────────────────────────────────────────
    # SYNC LOOP
    # ─────────────────────────────────────────────────────────────────────────

    def _sync_loop(self) -> None:
        """
        Sync positions kati ya Python tracker na EA kila sekunde 30.
        Inagundua positions zilizofungwa nje ya mfumo (manually).
        """
        logger.debug("Sync loop imeanza")
        while self._running:
            time.sleep(POSITION_SYNC_INTERVAL)
            if not self._running:
                break
            try:
                self._sync_positions()
            except Exception as e:
                logger.debug("Sync error: %s", e)

    def _sync_positions(self) -> None:
        """
        Linganisha positions za Python na EA.
        Gundua positions zilizofungwa bila taarifa ya Python.
        """
        if not self._client:
            return

        # Request positions kutoka EA
        manager = self._client._manager if hasattr(self._client, '_manager') else None
        if not manager:
            return

        # Pata positions zinazofuatiliwa na Python
        tracked_tickets = {
            pos.ticket for pos in self._tracker.get_all()
        }

        # Kwa sasa tu log — katika toleo kamili tutaomba positions kutoka EA
        if tracked_tickets:
            logger.debug(
                "Sync: %d positions zinafuatiliwa: %s",
                len(tracked_tickets),
                list(tracked_tickets)[:5],
            )

    # ─────────────────────────────────────────────────────────────────────────
    # TICK/OHLCV HANDLERS
    # ─────────────────────────────────────────────────────────────────────────

    def _on_tick(self, tick: "TickData") -> None:
        """Pokea tick mpya — sasisha bei ya positions."""
        price = tick.ask if True else tick.bid  # Simplified
        self._price_cache[tick.symbol] = price
        self._spread.record(tick.symbol, tick.spread_pips)
        self._tracker.update_price(tick.symbol, price)

    def _on_ohlcv(self, bar: "OHLCVBar") -> None:
        """Pokea bar mpya — sasisha ATR."""
        # ATR approximation kutoka range ya bar
        atr_approx = bar.high - bar.low
        # Weighted average na ATR ya zamani
        old_atr = self._atr_cache.get(bar.symbol, 0.0)
        if old_atr > 0:
            self._atr_cache[bar.symbol] = old_atr * 0.9 + atr_approx * 0.1
        else:
            self._atr_cache[bar.symbol] = atr_approx

    # ─────────────────────────────────────────────────────────────────────────
    # DATA ACCESS
    # ─────────────────────────────────────────────────────────────────────────

    @property
    def tracker(self) -> PositionTracker:
        return self._tracker

    @property
    def loss_guard(self) -> DailyLossGuard:
        return self._loss_guard

    def get_position(self, ticket: int) -> Optional[LivePosition]:
        return self._tracker.get(ticket)

    def get_positions(
        self,
        symbol     : str = "",
        account_id : str = "",
    ) -> List[LivePosition]:
        if symbol:
            return self._tracker.get_by_symbol(symbol)
        if account_id:
            return self._tracker.get_by_account(account_id)
        return self._tracker.get_all()

    def has_open_position(
        self,
        symbol     : str,
        direction  : str = "",
        account_id : str = "",
    ) -> bool:
        """Angalia kama kuna position wazi (kuzuia duplicate signals)."""
        positions = self._tracker.get_by_symbol(symbol)
        if account_id:
            positions = [p for p in positions
                        if p.account_id == account_id]
        if direction:
            return any(p.direction == direction for p in positions)
        return len(positions) > 0

    def get_position_count(
        self,
        symbol     : str = "",
        account_id : str = "",
    ) -> int:
        return self._tracker.count(symbol, account_id)

    def get_summary(self) -> PositionSummary:
        return self._tracker.get_summary()

    def get_day_stats(self) -> DayStats:
        return self._loss_guard.get_day_stats()

    def is_trading_allowed(self) -> Tuple[bool, str]:
        """
        Angalia kama biashara mpya inaruhusiwa.
        Inaitwa na TRADE_EXECUTOR kabla ya kila trade.
        """
        # Loss guard
        if self._loss_guard.is_stopped():
            day = self._loss_guard.get_day_stats()
            return (
                False,
                f"Daily loss limit imefikiwa ({day.daily_pnl_pct:.1%})"
            )

        # Max positions check
        max_pos = 21
        if _CFG:
            max_pos = getattr(
                cfg, "RISK_CONFIG", {}
            ).get("MAX_TOTAL_POSITIONS", 21)

        count = self._tracker.count()
        if count >= max_pos:
            return (
                False,
                f"Max positions {max_pos} imefikiwa (sasa {count})"
            )

        # EA connected check
        if self._client and not self._client.is_ea_connected():
            return False, "EA haijaungana — haiwezi kutekeleza biashara"

        return True, "OK"

    # ─────────────────────────────────────────────────────────────────────────
    # STATS NA REPORTING
    # ─────────────────────────────────────────────────────────────────────────

    def get_stats(self) -> Dict[str, Any]:
        """Pata takwimu za EAConnector."""
        uptime = time.time() - self._stats.get("start_time", time.time())
        return {
            **self._stats,
            "uptime_sec"        : round(uptime, 1),
            "positions_open"    : self._tracker.count(),
            "tracker_stats"     : self._tracker.get_stats(),
            "day_stats"         : asdict(self._loss_guard.get_day_stats()),
            "position_summary"  : asdict(self._tracker.get_summary()),
        }

    def print_positions(self) -> None:
        """Chapisha positions zote zilizo wazi."""
        positions = self._tracker.get_all()
        if not positions:
            print("  Hakuna positions zilizo wazi\n")
            return

        print("\n" + "═" * 80)
        print(f"  📋 POSITIONS ZILIZO WAZI ({len(positions)})")
        print("═" * 80)
        print(f"  {'Ticket':>8} {'Dir':4} {'Symbol':22} {'Lot':7} "
              f"{'Entry':10} {'SL':10} {'Pips':8} {'USD':8} {'Status':16}")
        print("  " + "─" * 78)

        for pos in sorted(positions, key=lambda p: p.open_time):
            pnl_icon = "🟢" if pos.pnl_usd >= 0 else "🔴"
            print(
                f"  #{pos.ticket:7d} {pos.direction:4} {pos.symbol:22} "
                f"{pos.remaining_lot:7.3f} {pos.entry_price:10.5f} "
                f"{pos.sl:10.5f} {pos.pnl_pips:+8.1f} "
                f"{pnl_icon}{pos.pnl_usd:+7.2f} {pos.status.value:16}"
            )

        summary = self._tracker.get_summary()
        print("  " + "─" * 78)
        print(
            f"  {'JUMLA':>36} {summary.total_lot:7.3f} "
            f"{'':22} {summary.total_pnl_usd:+8.2f}"
        )

        day = self._loss_guard.get_day_stats()
        print(f"\n  P/L Leo: {day.realized_pnl:+.2f}$ realized + "
              f"{summary.total_pnl_usd:+.2f}$ floating")
        print(f"  Drawdown: {day.max_drawdown:.2%} | "
              f"Trades: {day.total_trades} "
              f"(W:{day.winning_trades} L:{day.losing_trades})")
        print("═" * 80 + "\n")

    def print_stats(self) -> None:
        """Chapisha takwimu za EAConnector."""
        stats = self.get_stats()
        print("\n" + "═" * 60)
        print("  🔌 EA CONNECTOR STATS")
        print("═" * 60)
        print(f"  Running       : {self._running}")
        print(f"  Uptime        : {stats['uptime_sec']:.0f}s")
        print(f"  Cycles        : {stats['monitor_cycles']:,}")
        print()
        print(f"  Trailing Updates : {stats['trailing_updates']:,}")
        print(f"  Breakeven Moves  : {stats['be_moves']:,}")
        print(f"  Partial Closes   : {stats['partial_closes']:,}")
        print(f"  Forced Closes    : {stats['forced_closes']:,}")
        print(f"  Errors           : {stats['errors']:,}")
        print()
        day = self._loss_guard.get_day_stats()
        print(f"  Today P/L     : {day.realized_pnl:+.2f}$")
        print(f"  Today Trades  : {day.total_trades}")
        print(f"  Win Rate      : {day.win_rate:.1%}")
        print(f"  Max DD Today  : {day.max_drawdown:.2%}")
        print("═" * 60 + "\n")


# =============================================================================
# SEHEMU 10 ║ GLOBAL INSTANCE
# =============================================================================

_connector: Optional[EAConnector] = None


def get_connector() -> Optional[EAConnector]:
    """Pata global EAConnector instance."""
    return _connector


def init_connector(
    client              : Optional[BridgeClient] = None,
    trailing_method     : TrailingMethod = TrailingMethod.HYBRID,
    on_position_opened  : Optional[Callable] = None,
    on_position_closed  : Optional[Callable] = None,
    on_breakeven        : Optional[Callable] = None,
    on_partial_close    : Optional[Callable] = None,
    on_daily_limit      : Optional[Callable] = None,
    **kwargs,
) -> EAConnector:
    """
    Unda na anza global EAConnector.

    MATUMIZI KUTOKA TRADE_EXECUTOR:

        from EA_CONNECTOR import init_connector, get_connector

        connector = init_connector(
            on_position_closed=lambda pos, reason: learning.record(pos),
        )
        connector.start()

        # Baada ya signal execution
        connector.register_position(live_pos)

        # Angalia kabla ya trade mpya
        allowed, reason = connector.is_trading_allowed()
    """
    global _connector
    _connector = EAConnector(
        client             = client or get_client(),
        trailing_method    = trailing_method,
        on_position_opened = on_position_opened,
        on_position_closed = on_position_closed,
        on_breakeven       = on_breakeven,
        on_partial_close   = on_partial_close,
        on_daily_limit     = on_daily_limit,
        **kwargs,
    )
    _connector.start()
    return _connector


def shutdown_connector() -> None:
    """Simamisha global connector."""
    global _connector
    if _connector:
        _connector.stop()
        _connector = None


# =============================================================================
# SEHEMU 11 ║ CONVENIENCE FUNCTIONS
# =============================================================================

def register_trade(
    ticket     : int,
    symbol     : str,
    direction  : str,
    lot        : float,
    entry      : float,
    sl         : float,
    tp1        : float,
    tp2        : float = 0.0,
    tp3        : float = 0.0,
    magic      : int   = 140001,
    account_id : str   = "",
    **kwargs,
) -> Optional[LivePosition]:
    """
    Shorthand ya kusajili trade mpya.

    from EA_CONNECTOR import register_trade
    pos = register_trade(
        ticket=12345, symbol="XAUUSDm",
        direction="BUY", lot=0.01,
        entry=2400.0, sl=2390.0, tp1=2420.0,
    )
    """
    connector = get_connector()
    if not connector:
        return None

    pos = LivePosition(
        ticket      = ticket,
        symbol      = symbol,
        direction   = direction,
        lot_size    = lot,
        entry_price = entry,
        sl          = sl,
        tp1         = tp1,
        tp2         = tp2,
        tp3         = tp3,
        magic       = magic,
        account_id  = account_id,
        **kwargs,
    )
    ok = connector.register_position(pos)
    return pos if ok else None


def is_safe_to_trade(
    symbol     : str = "",
    direction  : str = "",
    account_id : str = "",
) -> Tuple[bool, str]:
    """
    Angalia kama biashara mpya inaruhusiwa.

    from EA_CONNECTOR import is_safe_to_trade
    ok, reason = is_safe_to_trade("XAUUSDm", "BUY")
    if not ok:
        print(f"Haiwezekani: {reason}")
    """
    connector = get_connector()
    if not connector:
        return True, "Connector haijaanzishwa"

    # Angalia kwa ujumla
    ok, reason = connector.is_trading_allowed()
    if not ok:
        return False, reason

    # Angalia kama symbol ina position tayari
    if symbol and connector.has_open_position(symbol, direction, account_id):
        count = connector.get_position_count(symbol)
        max_per_sym = 3
        if _CFG:
            max_per_sym = getattr(
                cfg, "RISK_CONFIG", {}
            ).get("MAX_POSITIONS_PER_SYMBOL", 3)
        if count >= max_per_sym:
            return (
                False,
                f"{symbol} tayari ina positions {count}/{max_per_sym}"
            )

    return True, "OK"


# =============================================================================
# SEHEMU 12 ║ DEMO / TEST
# =============================================================================

def _run_demo() -> None:
    """Demo ya EAConnector."""
    import signal as _sig

    print("╔══════════════════════════════════════════════════════════════╗")
    print("║  🔌 NANOBOT AI EA CONNECTOR — Demo Mode                      ║")
    print("╚══════════════════════════════════════════════════════════════╝\n")

    # Callbacks
    def on_opened(pos: LivePosition):
        print(f"  ✅ Opened: #{pos.ticket} {pos.direction} "
              f"{pos.symbol} lot={pos.lot_size}")

    def on_closed(pos: LivePosition, reason: CloseReason):
        icon = "💰" if pos.pnl_usd >= 0 else "📉"
        print(f"  {icon} Closed: #{pos.ticket} {pos.symbol} "
              f"reason={reason.value} pnl={pos.pnl_usd:+.2f}$")

    def on_be(pos: LivePosition):
        print(f"  🔒 Breakeven: #{pos.ticket} {pos.symbol} "
              f"SL→{pos.sl:.5f}")

    def on_partial(pos: LivePosition, tp_level: int, lot: float):
        print(f"  📊 TP{tp_level} Partial: #{pos.ticket} "
              f"{pos.symbol} {lot:.3f} lot")

    def on_daily_lim(stats: DayStats):
        print(f"  🚨 DAILY LOSS LIMIT: {stats.daily_pnl_pct:.2%}")

    print("  Inaanzisha connector...\n")
    connector = init_connector(
        on_position_opened = on_opened,
        on_position_closed = on_closed,
        on_breakeven       = on_be,
        on_partial_close   = on_partial,
        on_daily_limit     = on_daily_lim,
    )

    # Unda test positions
    test_positions = [
        LivePosition(
            ticket=10001, symbol="XAUUSDm", direction="BUY",
            lot_size=0.01, entry_price=2400.0,
            sl=2385.0, tp1=2420.0, tp2=2440.0, tp3=2460.0,
            magic=140001, account_id="EXNESS_MT5",
            signal_score=75.5, confidence=0.78,
            timeframe="H1", session="NY_LONDON_OVL",
            mode="INTRADAY", reasons=["MSS","FVG","BPR"],
        ),
        LivePosition(
            ticket=10002, symbol="EURUSDm", direction="SELL",
            lot_size=0.1, entry_price=1.0900,
            sl=1.0940, tp1=1.0850, tp2=1.0820,
            magic=140005, account_id="EXNESS_MT5",
            signal_score=68.0, confidence=0.70,
            timeframe="M15", session="LONDON",
            mode="INTRADAY",
        ),
        LivePosition(
            ticket=10003, symbol="Volatility 75 Index",
            direction="BUY",
            lot_size=0.001, entry_price=500.0,
            sl=490.0, tp1=520.0, tp2=540.0,
            magic=142001, account_id="DERIV_MT5",
            signal_score=72.0, confidence=0.73,
            timeframe="H1", mode="INTRADAY",
        ),
    ]

    print("  Inasajili test positions...\n")
    for pos in test_positions:
        connector.register_position(pos)

    # Simula bei zinazobadilika
    print("  Inasimula mabadiliko ya bei...\n")
    sim_prices = {
        "XAUUSDm"              : [2400, 2405, 2410, 2415, 2420, 2425],
        "EURUSDm"              : [1.0900, 1.0890, 1.0870, 1.0855, 1.0848],
        "Volatility 75 Index"  : [500, 505, 510, 515, 520, 525],
    }

    for step in range(6):
        print(f"  --- Price update {step + 1} ---")
        for sym, prices in sim_prices.items():
            if step < len(prices):
                price = prices[step]
                connector._price_cache[sym] = price
                connector._tracker.update_price(sym, price)

        # Run monitor cycle
        connector._run_monitor_cycle()
        connector.print_positions()
        time.sleep(0.3)

    # Test is_safe_to_trade
    print("  Tests ya is_safe_to_trade:")
    ok1, r1 = is_safe_to_trade("XAUUSDm", "BUY", "EXNESS_MT5")
    print(f"    XAUUSDm BUY (tayari ipo): ok={ok1} → {r1}")
    ok2, r2 = is_safe_to_trade("GBPUSDm", "BUY")
    print(f"    GBPUSDm BUY (mpya): ok={ok2} → {r2}")

    connector.print_stats()

    def shutdown(sig, frame):
        print("\n  Inasimamishwa...")
        shutdown_connector()
        print("  Kwaheri! 👋\n")
        exit(0)

    _sig.signal(_sig.SIGINT, shutdown)
    print("  Demo inaendelea — bonyeza Ctrl+C kusimamisha\n")
    try:
        while True:
            time.sleep(2)
            # Continue simulation
            for sym in sim_prices:
                import random
                old = connector._price_cache.get(sym, 0)
                if old:
                    new_p = old + random.uniform(-2, 2)
                    connector._price_cache[sym] = new_p
                    connector._tracker.update_price(sym, new_p)
            connector._run_monitor_cycle()
    except KeyboardInterrupt:
        shutdown(None, None)


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]

    if not args or args[0] == "demo":
        _run_demo()

    elif args[0] == "test":
        print("Inaendesha unit tests...\n")

        # Test LivePosition
        pos = LivePosition(
            ticket=99001, symbol="XAUUSDm", direction="BUY",
            lot_size=0.01, entry_price=2400.0,
            sl=2385.0, tp1=2420.0, magic=140001,
        )
        pos.update_price(2410.0)
        print(f"✅ LivePosition: pips={pos.current_pips:.1f} "
              f"rr={pos.rr_current:.2f}")

        # Test PositionTracker
        tracker = PositionTracker()
        tracker.add(pos)
        assert tracker.count() == 1
        assert tracker.has_position("XAUUSDm", "BUY")
        assert not tracker.has_position("EURUSDm")
        tracker.update_price("XAUUSDm", 2415.0)
        assert tracker.get(99001).current_price == 2415.0
        print(f"✅ PositionTracker: count={tracker.count()}")

        # Test TrailingStopEngine
        trail = TrailingStopEngine(activation_pips=10.0, atr_multiplier=0.8)
        pos.update_price(2415.0)
        new_sl = trail.calculate_new_sl(pos, current_atr=1.0)
        print(f"✅ TrailingStop: new_sl={new_sl} "
              f"(should_trail={trail.should_trail(pos)})")

        # Test BreakevenEngine
        be = BreakevenEngine(activation_pips=10.0, buffer_pips=2.0)
        assert be.should_move(pos)
        be_sl = be.calculate_be_sl(pos)
        expected = pos.entry_price + 2.0 * pos.pip_size
        assert abs(be_sl - expected) < 0.001, f"BE SL mismatch: {be_sl} vs {expected}"
        print(f"✅ BreakevenEngine: be_sl={be_sl:.5f}")

        # Test PartialCloseEngine
        partial = PartialCloseEngine(tp1_close_pct=0.50)
        pos.update_price(2420.0)
        assert partial.check_tp1(pos)
        close_lot = partial.get_close_lot(pos, 1)
        print(f"✅ PartialClose: TP1 hit, close_lot={close_lot:.3f}")

        # Test DailyLossGuard
        guard = DailyLossGuard(max_daily_loss_pct=0.05)
        guard._day_stats.start_balance = 10000.0
        status, pct = guard.update(-200.0, -100.0, 9700.0, 9700.0)
        print(f"✅ DailyLossGuard: status={status} pct={pct:.2%}")

        # Test EAConnector
        connector = EAConnector()
        connector.register_position(pos)
        assert connector.has_open_position("XAUUSDm")
        assert not connector.has_open_position("EURUSDm")
        count = connector.get_position_count()
        print(f"✅ EAConnector: {count} position(s)")

        # Test is_safe_to_trade logic
        allowed, reason = connector.is_trading_allowed()
        print(f"✅ is_trading_allowed: {allowed} — {reason}")

        summary = connector.get_summary()
        print(f"✅ Summary: {summary.total_positions} positions, "
              f"P/L=${summary.total_pnl_usd:.2f}")

        print("\n🎉 EA_CONNECTOR.py tests ZOTE zimepita!")

    else:
        print("MATUMIZI:")
        print("  python EA_CONNECTOR.py demo")
        print("  python EA_CONNECTOR.py test")
