#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
ADAPTOR.PY — NANOBOT AI CENTRAL INTELLIGENCE ADAPTOR v10.0
================================================================================
Toleo   : 10.0.0
Mwandishi: NanoBot AI Core Team

MAELEZO — Ubongo Mkuu wa Mfumo Wote:
    ADAPTOR.py ndiyo ubongo kamili wa NanoBot. Inaunganisha moduli zote na
    kufanya uamuzi wa mwisho wa kuingia au kutoingia kwenye biashara.

    Hapa ndipo:
      ✓ Kujifunza kutoka kwa matokeo ya biashara zilizopita (Adaptive Learning)
      ✓ Kupima ishara kwa kina (multi-factor Signal Scoring)
      ✓ Kuchambua hatari za kuingia (12-layer Risk Assessment)
      ✓ Kufanya uamuzi wa mwisho (Entry Decision Engine)
      ✓ Kuhesabu lot size kwa akili (Adaptive Lot Sizing)
      ✓ Kusimamia positions zilizo wazi (Position Intelligence)
      ✓ Kuunganika na MT5 (MT5 Adaptor)
      ✓ Kuunganika na Deriv WebSocket (Deriv Adaptor — VOLATILITY75)
      ✓ Kufuatilia utendaji kamili (Performance Tracker + Learning Feedback)
      ✓ Kusimamia symbols zote 9 kwa wakati mmoja

MZUNGUKO WA KAZI (Decision Pipeline):
    1. Pata data ya soko (MT5 / Deriv / yfinance)
    2. STRUCTURE_ENGINE → generate_signal(df)
    3. LIQUIDITY_ENGINE  → get_snapshot(df)
    4. mtf_manager       → get_mtf_bias(symbol, tf)
    5. symbol_info       → get_symbol_info(symbol)
    6. AdaptiveLearning  → adjust_weights(signal, history)
    7. SignalScorer      → compute_final_score(all_inputs)
    8. RiskAssessor      → assess_12_layers(signal, account)
    9. EntryDecision     → go / no_go + reasoning
   10. AdaptiveLotSizer  → compute_lot(balance, score, risk_report)
   11. MT5/Deriv         → send_order(...)
   12. PositionIntelligence → monitor + trailing + BE + partial
   13. PerformanceTracker  → record_outcome → feedback loop

SYMBOLS (9):
    XAUUSDm, BTCUSDm, USTECm, US30m, SP500m,
    EURUSDm, GBPUSDm, USDJPYm, VOLATILITY75

KANUNI:
    MAX_POSITIONS_PER_SYMBOL = 3
    MAX_TOTAL_POSITIONS      = 27  (9 × 3)
================================================================================
"""
from __future__ import annotations

import csv, json, logging, math, os, sqlite3, threading, time, warnings
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum, auto
from pathlib import Path
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

# ── Optional: MT5 ──────────────────────────────────────────────────────────────
try:
    import MetaTrader5 as mt5
    _MT5 = True
except ImportError:
    mt5 = None
    _MT5 = False

# ── Optional: WebSocket (Deriv) ────────────────────────────────────────────────
try:
    import websockets, asyncio
    _WS = True
except ImportError:
    _WS = False

# ── Optional: requests (Notifications) ────────────────────────────────────────
try:
    import requests as _requests
    _REQ = True
except ImportError:
    _REQ = False

# ── NanoBot Modules ────────────────────────────────────────────────────────────
try:
    from STRUCTURE_ENGINE import (
        StructureEngine, StructureScanner, StructureSignal,
        SignalStrength, generate_signal, scan_all_symbols,
    )
    _STRUCT = True
except ImportError:
    _STRUCT = False

try:
    from LIQUIDITY_ENGINE import (
        LiquidityEngine, get_snapshot as liq_snapshot,
        get_confluence, get_market_structure,
    )
    _LIQ = True
except ImportError:
    _LIQ = False

try:
    from mtf_manager import MTFManager, get_htf_bias
    _MTF = True
except ImportError:
    _MTF = False

try:
    from symbol_info import (
        SYMBOL_REGISTRY, normalize_symbol_name, PipLotEngine,
        SymbolIntelligenceEngine, get_symbol_info, EPS,
    )
    _SYMINFO = True
    EPS = EPS
except ImportError:
    _SYMINFO = False
    EPS = 1e-10

# ── Logger ─────────────────────────────────────────────────────────────────────
logger = logging.getLogger("NanoBot_ADAPTOR")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)-8s %(name)s: %(message)s"))
    logger.addHandler(_h)
logger.setLevel(logging.INFO)

# ==============================================================================
# SECTION 1: CONSTANTS & SYSTEM CONFIG
# ==============================================================================

ACTIVE_SYMBOLS: List[str] = [
    "XAUUSDm", "BTCUSDm", "USTECm", "US30m", "SP500m",
    "EURUSDm", "GBPUSDm", "USDJPYm", "VOLATILITY75",
]

MAX_POSITIONS_PER_SYMBOL  = 3
MAX_TOTAL_POSITIONS       = 27   # 9 × 3
MIN_CONFIDENCE_THRESHOLD  = 0.55
MIN_SIGNAL_SCORE          = 55.0
MIN_RISK_REWARD           = 1.5
MAX_RISK_REWARD           = 5.0
DEFAULT_RISK_PCT          = 0.02
MAX_DAILY_LOSS_PCT        = 0.06
MAX_WEEKLY_LOSS_PCT       = 0.12
MAX_MONTHLY_LOSS_PCT      = 0.20
MAX_CONSECUTIVE_LOSSES    = 4
MAGIC_NUMBER              = 987654
DEFAULT_DEVIATION         = 20

# Balance Tiers → Base Lot
BALANCE_TIERS: List[Tuple[float, float]] = [
    (10,      0.01),
    (50,      0.02),
    (100,     0.03),
    (200,     0.05),
    (500,     0.08),
    (1_000,   0.10),
    (2_000,   0.15),
    (5_000,   0.25),
    (10_000,  0.50),
    (15_000,  0.75),
    (20_000,  1.00),
    (25_000,  2.00),
    (float("inf"), 2.00),
]

# Symbol pip sizes
PIP_SIZES: Dict[str, float] = {
    "EURUSDm": 0.0001, "GBPUSDm": 0.0001, "USDJPYm": 0.01,
    "XAUUSDm": 0.01,   "BTCUSDm": 1.0,    "USTECm": 0.25,
    "US30m": 1.0,      "SP500m": 0.25,    "VOLATILITY75": 0.001,
}

# Tick values (USD per pip per 0.01 lot)
TICK_VALUES: Dict[str, float] = {
    "EURUSDm": 0.10, "GBPUSDm": 0.10, "USDJPYm": 0.09,
    "XAUUSDm": 0.10, "BTCUSDm": 1.00, "USTECm": 0.25,
    "US30m": 1.00,   "SP500m": 0.25,  "VOLATILITY75": 0.10,
}

DERIV_WS_URL = "wss://ws.binaryws.com/websockets/v3?app_id=1089"

# ==============================================================================
# SECTION 2: ENUMS & DATACLASSES
# ==============================================================================

class Decision(Enum):
    GO         = "GO"
    NO_GO      = "NO_GO"
    WAIT       = "WAIT"
    EMERGENCY  = "EMERGENCY"

class TradeStatus(Enum):
    PENDING  = "PENDING"
    OPEN     = "OPEN"
    CLOSED   = "CLOSED"
    ERROR    = "ERROR"
    BREAKEVEN= "BREAKEVEN"

class RiskLevel(Enum):
    LOW      = "LOW"
    MODERATE = "MODERATE"
    HIGH     = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass
class SymbolState:
    """Hali ya kila symbol — idadi ya positions, performance, nk."""
    symbol:            str
    open_positions:    int   = 0
    wins:              int   = 0
    losses:            int   = 0
    consecutive_wins:  int   = 0
    consecutive_losses:int   = 0
    daily_pnl:         float = 0.0
    total_pnl:         float = 0.0
    last_signal_time:  Optional[datetime] = None
    suspended:         bool  = False
    suspend_reason:    str   = ""

    @property
    def win_rate(self) -> float:
        tot = self.wins + self.losses
        return self.wins / tot if tot > 0 else 0.5

    @property
    def can_open(self) -> bool:
        return not self.suspended and self.open_positions < MAX_POSITIONS_PER_SYMBOL


@dataclass
class TradeRecord:
    """Kumbukumbu kamili ya kila biashara"""
    ticket:            str
    symbol:            str
    direction:         str        # BUY / SELL
    entry_price:       float
    sl:                float
    tp1:               float
    tp2:               float
    tp3:               float
    lot_size:          float
    signal_score:      float
    confidence:        float
    signal_type:       str
    session:           str
    timeframe:         str
    status:            TradeStatus = TradeStatus.PENDING
    close_price:       float       = 0.0
    pnl_pips:          float       = 0.0
    pnl_usd:           float       = 0.0
    open_time:         Optional[datetime] = None
    close_time:        Optional[datetime] = None
    close_reason:      str          = ""
    htf_bias:          str          = ""
    liquidity_score:   float        = 0.0
    risk_report:       Dict         = field(default_factory=dict)
    breakeven_moved:   bool         = False
    partial_closed:    bool         = False
    magic:             int          = MAGIC_NUMBER

    def to_dict(self) -> Dict:
        d = {k: v for k, v in self.__dict__.items()}
        d['status'] = self.status.value
        d['open_time']  = str(self.open_time)  if self.open_time  else None
        d['close_time'] = str(self.close_time) if self.close_time else None
        return d

    @property
    def is_open(self) -> bool:
        return self.status in (TradeStatus.OPEN, TradeStatus.BREAKEVEN)

    @property
    def rr_ratio(self) -> float:
        sl_d = abs(self.entry_price - self.sl)
        tp_d = abs(self.tp1 - self.entry_price)
        return tp_d / sl_d if sl_d > EPS else 0.0


@dataclass
class SignalDecision:
    """Uamuzi wa mwisho kwa kila ishara"""
    symbol:          str
    direction:       str
    decision:        Decision
    signal_score:    float
    final_score:     float
    confidence:      float
    lot_size:        float
    entry_price:     float
    sl:              float
    tp1:             float
    tp2:             float
    tp3:             float
    risk_level:      RiskLevel
    risk_report:     Dict          = field(default_factory=dict)
    reasoning:       List[str]     = field(default_factory=list)
    warnings:        List[str]     = field(default_factory=list)
    learning_boost:  float         = 0.0
    timestamp:       Optional[datetime] = None

    def is_executable(self) -> bool:
        return (self.decision == Decision.GO and
                self.final_score >= MIN_SIGNAL_SCORE and
                self.lot_size > 0 and
                self.risk_level not in (RiskLevel.HIGH, RiskLevel.CRITICAL))


@dataclass
class RiskReport:
    """Ripoti kamili ya tathmini ya hatari"""
    passed:              bool
    risk_level:          RiskLevel
    score:               float         # 0 = hatari kubwa, 100 = salama kabisa
    checks:              Dict[str, bool] = field(default_factory=dict)
    warnings:            List[str]       = field(default_factory=list)
    blockers:            List[str]       = field(default_factory=list)
    daily_loss_pct:      float = 0.0
    weekly_loss_pct:     float = 0.0
    consecutive_losses:  int   = 0
    total_open:          int   = 0
    symbol_open:         int   = 0
    exposure_pct:        float = 0.0


# ==============================================================================
# SECTION 3: UTILITY FUNCTIONS
# ==============================================================================

def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)

def _clip(v: float, lo: float, hi: float) -> float:
    return float(max(lo, min(hi, v)))

def _div(a: float, b: float, default: float = 0.0) -> float:
    return float(a / b) if abs(b) > EPS else default

def _pct(v: float, total: float) -> float:
    return _div(v, total) * 100

def _sigmoid(x: float, k: float = 5.0) -> float:
    try:    return 1.0 / (1.0 + math.exp(-k * x))
    except: return 0.0 if x < 0 else 1.0

def _base_lot_from_balance(balance: float) -> float:
    """Pata base lot kutoka kwa tiers za balance"""
    for threshold, lot in BALANCE_TIERS:
        if balance < threshold:
            return lot
    return 2.00

def _pip_size(symbol: str) -> float:
    for sym, pip in PIP_SIZES.items():
        if sym.upper() in symbol.upper() or symbol.upper() in sym.upper():
            return pip
    return 0.0001

def _tick_val(symbol: str) -> float:
    for sym, tv in TICK_VALUES.items():
        if sym.upper() in symbol.upper() or symbol.upper() in sym.upper():
            return tv
    return 0.10

def _lot_step(symbol: str) -> float:
    if 'BTC' in symbol.upper() or 'CRYPTO' in symbol.upper(): return 0.01
    return 0.01

def _round_lot(lot: float, symbol: str) -> float:
    step = _lot_step(symbol)
    return max(0.01, round(round(lot / step) * step, 2))

# ==============================================================================
# SECTION 4: ADAPTIVE LEARNING ENGINE
# ==============================================================================

class AdaptiveLearningEngine:
    """
    Injini ya kujifunza — inafuatilia matokeo na kurekebisha uzito wa ishara.

    Inajifunza kutoka kwa:
      - Win/loss per symbol
      - Win/loss per session (Asia/London/NY)
      - Win/loss per signal_type (OB_RETEST, FVG_FILL, MSS_BUY, nk)
      - Win/loss per timeframe
      - Win/loss per volatility_regime
      - Win/loss per hour of day
      - Win/loss per confluence_score bucket
      - Streak analysis kwa kila symbol

    Score ya mwisho inabadilishwa kulingana na historia hii.
    """

    def __init__(self, db_path: str = "nanobot_learning.db",
                  min_samples: int = 10, decay: float = 0.92):
        self.db_path     = db_path
        self.min_samples = min_samples
        self.decay       = decay        # Uzito wa matukio ya zamani (0.9 = 10% decay/trade)
        self._lock       = threading.Lock()
        self._stats: Dict[str, Dict] = defaultdict(lambda: defaultdict(lambda: {
            'wins': 0, 'losses': 0, 'total_pnl': 0.0, 'samples': 0,
            'weighted_wins': 0.0, 'weighted_total': 0.0,
        }))
        self._setup_db()
        self._load_from_db()

    def _setup_db(self):
        """Unda jedwali la SQLite kwa kujifunza"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.execute("""CREATE TABLE IF NOT EXISTS learning_stats (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                dimension   TEXT NOT NULL,
                key         TEXT NOT NULL,
                wins        INTEGER DEFAULT 0,
                losses      INTEGER DEFAULT 0,
                total_pnl   REAL DEFAULT 0.0,
                samples     INTEGER DEFAULT 0,
                weighted_wins  REAL DEFAULT 0.0,
                weighted_total REAL DEFAULT 0.0,
                updated_at  TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(dimension, key)
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS trade_history (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket      TEXT,
                symbol      TEXT,
                direction   TEXT,
                signal_type TEXT,
                session     TEXT,
                timeframe   TEXT,
                confidence  REAL,
                signal_score REAL,
                pnl_pips    REAL,
                pnl_usd     REAL,
                outcome     TEXT,
                hour        INTEGER,
                vol_regime  TEXT,
                confluence_bucket INTEGER,
                entry_time  TEXT,
                close_time  TEXT
            )""")
            conn.commit(); conn.close()
        except Exception as e:
            logger.warning("DB setup error: %s", e)

    def _load_from_db(self):
        """Pakia stats kutoka kwa DB"""
        try:
            conn = sqlite3.connect(self.db_path)
            rows = conn.execute("SELECT dimension, key, wins, losses, total_pnl, samples, weighted_wins, weighted_total FROM learning_stats").fetchall()
            for dim, key, w, l, p, s, ww, wt in rows:
                self._stats[dim][key] = {
                    'wins': w, 'losses': l, 'total_pnl': p, 'samples': s,
                    'weighted_wins': ww, 'weighted_total': wt,
                }
            conn.close()
        except Exception as e:
            logger.debug("DB load: %s", e)

    def _save_stat(self, dimension: str, key: str, data: Dict):
        """Hifadhi stat kwenye DB"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.execute("""INSERT INTO learning_stats(dimension,key,wins,losses,total_pnl,samples,weighted_wins,weighted_total)
                VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(dimension,key) DO UPDATE SET
                wins=excluded.wins, losses=excluded.losses, total_pnl=excluded.total_pnl,
                samples=excluded.samples, weighted_wins=excluded.weighted_wins,
                weighted_total=excluded.weighted_total, updated_at=CURRENT_TIMESTAMP""",
                (dimension, str(key), data['wins'], data['losses'], data['total_pnl'],
                 data['samples'], data['weighted_wins'], data['weighted_total']))
            conn.commit(); conn.close()
        except Exception as e:
            logger.debug("DB save: %s", e)

    def record_outcome(self, trade: TradeRecord):
        """Rekodi matokeo ya biashara — sehemu kuu ya kujifunza"""
        with self._lock:
            won   = trade.pnl_usd > 0
            pnl   = trade.pnl_usd
            hour  = trade.open_time.hour if trade.open_time else 12
            conf_bucket = int(trade.confidence * 10) * 10  # 0,10,20,...,100

            dimensions = {
                'symbol':      trade.symbol,
                'session':     trade.session,
                'signal_type': trade.signal_type,
                'timeframe':   trade.timeframe,
                'hour':        str(hour),
                'conf_bucket': str(conf_bucket),
                'direction':   trade.direction,
            }

            for dim, key in dimensions.items():
                if not key: continue
                s = self._stats[dim][key]
                # Apply decay to existing weights
                s['weighted_wins']  *= self.decay
                s['weighted_total'] *= self.decay
                # Add new outcome
                if won:
                    s['wins'] += 1
                    s['weighted_wins']  += 1.0
                else:
                    s['losses'] += 1
                s['weighted_total'] += 1.0
                s['total_pnl'] += pnl
                s['samples']   += 1
                self._save_stat(dim, key, s)

            # Hifadhi kwenye history
            try:
                conn = sqlite3.connect(self.db_path)
                conn.execute("""INSERT INTO trade_history
                    (ticket,symbol,direction,signal_type,session,timeframe,confidence,
                     signal_score,pnl_pips,pnl_usd,outcome,hour,entry_time,close_time)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (trade.ticket, trade.symbol, trade.direction, trade.signal_type,
                     trade.session, trade.timeframe, trade.confidence,
                     trade.signal_score, trade.pnl_pips, trade.pnl_usd,
                     'WIN' if won else 'LOSS', hour,
                     str(trade.open_time), str(trade.close_time)))
                conn.commit(); conn.close()
            except Exception as e:
                logger.debug("History save: %s", e)

    def get_boost(self, symbol: str, session: str, signal_type: str,
                   timeframe: str, confidence: float, direction: str) -> float:
        """
        Hesabu boost ya kujifunza (-0.25 hadi +0.35).
        Inajumuisha uzito wa mwelekeo wote wa kujifunza.
        """
        with self._lock:
            boosts = []
            conf_bucket = str(int(confidence * 10) * 10)
            hour = str(_now().hour)

            checks = [
                ('symbol',      symbol),
                ('session',     session),
                ('signal_type', signal_type),
                ('timeframe',   timeframe),
                ('conf_bucket', conf_bucket),
                ('direction',   direction),
                ('hour',        hour),
            ]

            for dim, key in checks:
                s = self._stats[dim].get(str(key), {})
                if s.get('weighted_total', 0) < max(3, self.min_samples * 0.3):
                    continue
                wr = _div(s['weighted_wins'], s['weighted_total'], 0.5)
                # Neutral = 0.5, zaidi = boost chanya, chini = boost hasi
                b = (wr - 0.5) * 0.7   # Scale: max ±0.35
                boosts.append(b)

            if not boosts: return 0.0
            # Wastani wa uzito, symbol + signal_type wana uzito zaidi
            w = [1.5, 1.2, 1.4, 1.0, 0.8, 0.7, 0.6][:len(boosts)]
            total_w = sum(w); final = sum(b * wt for b, wt in zip(boosts, w)) / total_w
            return _clip(final, -0.25, 0.35)

    def get_symbol_win_rate(self, symbol: str) -> float:
        s = self._stats['symbol'].get(symbol, {})
        if s.get('samples', 0) < 5: return 0.5
        return _div(s['weighted_wins'], s['weighted_total'], 0.5)

    def get_stats_report(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        """Ripoti ya kujifunza kwa symbol au jumla"""
        with self._lock:
            report: Dict[str, Any] = {}
            dims = ['symbol', 'session', 'signal_type', 'timeframe', 'direction']
            for dim in dims:
                report[dim] = {}
                for key, s in self._stats[dim].items():
                    if s['samples'] < 3: continue
                    wr = _div(s['weighted_wins'], s['weighted_total'], 0.5)
                    report[dim][key] = {
                        'win_rate': round(wr, 3),
                        'samples': s['samples'],
                        'total_pnl': round(s['total_pnl'], 2),
                    }
            return report

# ==============================================================================
# SECTION 5: SIGNAL SCORING ENGINE
# ==============================================================================

class SignalScoringEngine:
    """
    Injini ya kupima ishara kwa kina (0-100).

    Vipengele vya alama (weights):
      - Structure Score (ishara kutoka STRUCTURE_ENGINE)  → 30 pts
      - Liquidity Context (kutoka LIQUIDITY_ENGINE)        → 25 pts
      - HTF Bias Alignment (kutoka mtf_manager)            → 15 pts
      - Confluence (OB + FVG + MSS makubaliano)            → 15 pts
      - Session / Kill Zone timing                         → 10 pts
      - Adaptive Learning Boost                            → ±5 pts
    """

    def compute(self,
                signal_data: Dict[str, Any],
                liquidity_snap: Dict[str, Any],
                htf_bias: Dict[str, Any],
                learning_boost: float = 0.0,
                symbol_state: Optional[SymbolState] = None) -> float:
        """
        Huhesabu alama ya mwisho (0-100) kutoka kwa vipengele vyote.

        Parameters:
          signal_data    — matokeo ya STRUCTURE_ENGINE.generate_signal()
          liquidity_snap — matokeo ya LIQUIDITY_ENGINE.get_snapshot()
          htf_bias       — matokeo ya mtf_manager.get_htf_bias()
          learning_boost — boost kutoka AdaptiveLearningEngine (-0.25 hadi +0.35)
          symbol_state   — hali ya symbol (streak, positions, nk)

        Returns:
          float: alama 0-100
        """
        score = 0.0

        # ── 1. Structure Score (max 30) ────────────────────────────────────────
        raw_conf = float(signal_data.get('confidence', 0.0))
        strength = signal_data.get('strength', 'WEAK')
        str_pts  = {'INSTITUTIONAL': 30, 'STRONG': 24, 'MODERATE': 16,
                     'WEAK': 8, 'INVALID': 0}.get(strength, 0)
        conf_pts = raw_conf * 30
        s1       = _clip((str_pts * 0.5 + conf_pts * 0.5), 0, 30)
        score   += s1

        # ── 2. Liquidity Context (max 25) ─────────────────────────────────────
        liq_score_d  = liquidity_snap.get('liquidity_score', {})
        liq_score    = float(liq_score_d.get('score', 50) if isinstance(liq_score_d, dict) else liq_score_d)
        s2           = _clip(liq_score / 100 * 25, 0, 25)

        # Bonus: sweep + order flow alignment kwa direction
        direction = signal_data.get('direction', '')
        sweeps    = liquidity_snap.get('sweeps', {})
        ofs       = liquidity_snap.get('order_flow_shift', {})
        if direction == 'BUY':
            if sweeps.get('BUY'): s2 = min(25, s2 + 3)
            if ofs.get('direction') == 'BULLISH': s2 = min(25, s2 + 2)
        elif direction == 'SELL':
            if sweeps.get('SELL'): s2 = min(25, s2 + 3)
            if ofs.get('direction') == 'BEARISH': s2 = min(25, s2 + 2)
        score += s2

        # ── 3. HTF Bias Alignment (max 15) ────────────────────────────────────
        htf_dir = htf_bias.get('direction', 'NEUTRAL') if isinstance(htf_bias, dict) else 'NEUTRAL'
        htf_str = htf_bias.get('strength', 0.5)        if isinstance(htf_bias, dict) else 0.5
        if direction and htf_dir:
            if (direction == 'BUY'  and 'BULL' in htf_dir.upper()) or \
               (direction == 'SELL' and 'BEAR' in htf_dir.upper()):
                s3 = _clip(float(htf_str) * 15, 5, 15)  # Aligned
            elif htf_dir == 'NEUTRAL':
                s3 = 7.5
            else:
                s3 = 2.0  # Opposite HTF — punti
        else:
            s3 = 7.0
        score += s3

        # ── 4. Confluence (OB + FVG + MSS) (max 15) ───────────────────────────
        conf_d  = liquidity_snap.get('confluence', {})
        c_score = float(conf_d.get('score', 50) if isinstance(conf_d, dict) else 50)
        c_dir   = conf_d.get('direction', 'NEUTRAL') if isinstance(conf_d, dict) else 'NEUTRAL'
        s4      = _clip(c_score / 100 * 15, 0, 15)
        if direction and c_dir:
            if (direction == 'BUY' and 'BULL' in c_dir) or \
               (direction == 'SELL' and 'BEAR' in c_dir):
                s4 = min(15, s4 + 2)
        # OB/FVG bonus
        obs = liquidity_snap.get('order_blocks', {})
        fvg = liquidity_snap.get('fvg', {})
        has_ob  = bool(obs.get('nearest_bull_ob' if direction=='BUY' else 'nearest_bear_ob'))
        has_fvg = bool(fvg.get('nearest_bull_fvg' if direction=='BUY' else 'nearest_bear_fvg'))
        if has_ob  and has_fvg:  s4 = min(15, s4 + 3)
        elif has_ob or has_fvg:  s4 = min(15, s4 + 1.5)
        score += s4

        # ── 5. Session / Kill Zone (max 10) ───────────────────────────────────
        kz   = liquidity_snap.get('kill_zone', {})
        sess = liquidity_snap.get('session_highs_lows', {})
        curr_sess = sess.get('current_session', '') if isinstance(sess, dict) else ''
        kz_active = kz.get('active', False) if isinstance(kz, dict) else False
        kz_score  = float(kz.get('activity_score', 0.5) if isinstance(kz, dict) else 0.5)
        if kz_active:
            s5 = _clip(kz_score * 10, 6, 10)
        elif curr_sess in ('LONDON', 'NEW_YORK', 'ASIA'):
            s5 = 6.0
        else:
            s5 = 3.0
        score += s5

        # ── 6. Adaptive Learning Boost (±5) ──────────────────────────────────
        boost_pts = learning_boost * 14.3  # Scale: 0.35 × 14.3 ≈ 5
        score    += _clip(boost_pts, -5.0, 5.0)

        # ── 7. Streak / Symbol State Bonus ───────────────────────────────────
        if symbol_state:
            if symbol_state.consecutive_wins >= 3:   score = min(100, score + 2)
            if symbol_state.consecutive_losses >= 2: score = max(0, score - 3)
            if symbol_state.consecutive_losses >= 3: score = max(0, score - 5)

        return round(_clip(score, 0, 100), 2)

    def grade(self, score: float) -> str:
        """Alama ya maandishi kutoka kwa nambari"""
        if score >= 88: return "INSTITUTIONAL"
        if score >= 75: return "STRONG"
        if score >= 62: return "MODERATE"
        if score >= 50: return "WEAK"
        return "INVALID"

# ==============================================================================
# SECTION 6: RISK ASSESSOR — TATHMINI YA HATARI (12 LAYERS)
# ==============================================================================

class RiskAssessor:
    """
    Tathmini ya hatari kwa tabaka 12 kabla ya kila biashara.

    Tabaka za tathmini:
      01. Drawdown ya siku (daily loss limit)
      02. Drawdown ya wiki (weekly loss limit)
      03. Drawdown ya mwezi (monthly loss limit)
      04. Hasara mfululizo (consecutive losses)
      05. Idadi ya positions wazi (max total)
      06. Idadi ya positions kwa symbol (max per symbol)
      07. Jumla ya exposure (total risk in market)
      08. Uwiano wa hatari/faida (R:R ratio check)
      09. Volatility ya soko (ATR-based)
      10. Session ya biashara (liquidity check)
      11. Emergency stop status
      12. Symbol suspension status

    Score ya hatari: 100 = salama kabisa, 0 = hatari kubwa
    """

    def assess(self,
               symbol: str,
               direction: str,
               entry: float,
               sl: float,
               tp1: float,
               lot_size: float,
               balance: float,
               account: Dict[str, Any],
               symbol_state: SymbolState,
               open_trades: List[TradeRecord],
               signal_score: float = 60.0,
               liquidity_snap: Optional[Dict] = None) -> RiskReport:

        checks: Dict[str, bool] = {}
        warnings: List[str]     = []
        blockers: List[str]     = []

        daily_pnl   = account.get('daily_pnl',   0.0)
        weekly_pnl  = account.get('weekly_pnl',  0.0)
        monthly_pnl = account.get('monthly_pnl', 0.0)
        equity      = account.get('equity', balance)
        total_open  = len([t for t in open_trades if t.is_open])
        sym_open    = symbol_state.open_positions
        consec_loss = symbol_state.consecutive_losses
        emergency   = account.get('emergency_stop', False)

        # ── 1. Daily drawdown ─────────────────────────────────────────────────
        daily_pct = abs(_div(daily_pnl, balance)) if daily_pnl < 0 else 0
        c1 = daily_pct < MAX_DAILY_LOSS_PCT
        checks['daily_drawdown'] = c1
        if not c1:
            blockers.append(f"Hasara ya siku ni {daily_pct:.1%} (limit {MAX_DAILY_LOSS_PCT:.0%})")
        elif daily_pct > MAX_DAILY_LOSS_PCT * 0.75:
            warnings.append(f"Hasara ya siku inakaribia limit ({daily_pct:.1%})")

        # ── 2. Weekly drawdown ────────────────────────────────────────────────
        weekly_pct = abs(_div(weekly_pnl, balance)) if weekly_pnl < 0 else 0
        c2 = weekly_pct < MAX_WEEKLY_LOSS_PCT
        checks['weekly_drawdown'] = c2
        if not c2:
            blockers.append(f"Hasara ya wiki ni {weekly_pct:.1%} (limit {MAX_WEEKLY_LOSS_PCT:.0%})")

        # ── 3. Monthly drawdown ───────────────────────────────────────────────
        monthly_pct = abs(_div(monthly_pnl, balance)) if monthly_pnl < 0 else 0
        c3 = monthly_pct < MAX_MONTHLY_LOSS_PCT
        checks['monthly_drawdown'] = c3
        if not c3:
            blockers.append(f"Hasara ya mwezi ni {monthly_pct:.1%} (limit {MAX_MONTHLY_LOSS_PCT:.0%})")

        # ── 4. Consecutive losses ─────────────────────────────────────────────
        c4 = consec_loss < MAX_CONSECUTIVE_LOSSES
        checks['consecutive_losses'] = c4
        if not c4:
            blockers.append(f"Hasara mfululizo: {consec_loss} (limit {MAX_CONSECUTIVE_LOSSES})")
        elif consec_loss >= 2:
            warnings.append(f"Hasara mfululizo {consec_loss} — tahadhari!")

        # ── 5. Total open positions ───────────────────────────────────────────
        c5 = total_open < MAX_TOTAL_POSITIONS
        checks['max_total_positions'] = c5
        if not c5:
            blockers.append(f"Positions wazi: {total_open}/{MAX_TOTAL_POSITIONS}")

        # ── 6. Symbol open positions ──────────────────────────────────────────
        c6 = sym_open < MAX_POSITIONS_PER_SYMBOL
        checks['symbol_positions'] = c6
        if not c6:
            blockers.append(f"{symbol}: {sym_open}/{MAX_POSITIONS_PER_SYMBOL} positions tayari")

        # ── 7. Total exposure ─────────────────────────────────────────────────
        total_exposure_risk = sum(
            abs(t.entry_price - t.sl) * t.lot_size * 100
            for t in open_trades if t.is_open
        )
        exposure_pct = _div(total_exposure_risk, balance)
        c7 = exposure_pct < 0.12  # Max 12% total exposure
        checks['total_exposure'] = c7
        if not c7:
            warnings.append(f"Jumla ya exposure: {exposure_pct:.1%} (juu sana)")

        # ── 8. Risk/Reward ratio ──────────────────────────────────────────────
        sl_dist = abs(entry - sl)
        tp_dist = abs(tp1 - entry)
        rr = _div(tp_dist, sl_dist, 0.0)
        c8 = rr >= MIN_RISK_REWARD
        checks['rr_ratio'] = c8
        if not c8:
            blockers.append(f"R:R ratio {rr:.2f} ni chini ya kiwango ({MIN_RISK_REWARD})")
        elif rr > MAX_RISK_REWARD:
            warnings.append(f"R:R {rr:.2f} ni juu sana — angalia SL/TP")

        # ── 9. Volatility check ───────────────────────────────────────────────
        vol_regime = 'NORMAL'
        if liquidity_snap:
            vol_regime = liquidity_snap.get('volatility_regime', 'NORMAL')
        c9 = vol_regime != 'NEWS_SPIKE'
        checks['volatility'] = c9
        if not c9:
            blockers.append("Volatility ya habari (NEWS_SPIKE) — hatari ya kuingia")
        elif vol_regime == 'HIGH':
            warnings.append("Volatility ya juu — punguza lot")

        # ── 10. Session liquidity ─────────────────────────────────────────────
        kz = {}
        if liquidity_snap:
            kz = liquidity_snap.get('kill_zone', {}) or {}
        sess_hl = {}
        if liquidity_snap:
            sess_hl = liquidity_snap.get('session_highs_lows', {}) or {}
        curr_sess = sess_hl.get('current_session', 'LONDON') if isinstance(sess_hl, dict) else 'LONDON'
        c10 = curr_sess != 'OFF_PEAK' or (isinstance(kz, dict) and kz.get('active', False))
        checks['session_liquidity'] = c10
        if not c10:
            warnings.append(f"Session ya sasa ({curr_sess}) ina liquidity ndogo")

        # ── 11. Emergency stop ────────────────────────────────────────────────
        c11 = not emergency
        checks['emergency_stop'] = c11
        if not c11:
            blockers.append("EMERGENCY STOP imewashwa — hakuna biashara mpya")

        # ── 12. Symbol suspension ─────────────────────────────────────────────
        c12 = not symbol_state.suspended
        checks['symbol_suspended'] = c12
        if not c12:
            blockers.append(f"{symbol} imesimamishwa: {symbol_state.suspend_reason}")

        # ── Hesabu alama ya hatari ────────────────────────────────────────────
        passed_count = sum(checks.values())
        raw_score    = _div(passed_count, len(checks)) * 100
        has_blockers = len(blockers) > 0
        passed       = not has_blockers and raw_score >= 70

        if has_blockers or raw_score < 40:   risk_lv = RiskLevel.CRITICAL
        elif raw_score < 60 or len(warnings) >= 3: risk_lv = RiskLevel.HIGH
        elif raw_score < 80 or len(warnings) >= 2: risk_lv = RiskLevel.MODERATE
        else:                                       risk_lv = RiskLevel.LOW

        # Punguza alama kwa signal_score ndogo
        if signal_score < MIN_SIGNAL_SCORE:
            raw_score = max(0, raw_score - 15)
            warnings.append(f"Signal score {signal_score:.1f} ni ndogo (min {MIN_SIGNAL_SCORE})")

        return RiskReport(
            passed=passed, risk_level=risk_lv, score=round(raw_score, 1),
            checks=checks, warnings=warnings, blockers=blockers,
            daily_loss_pct=daily_pct, weekly_loss_pct=weekly_pct,
            consecutive_losses=consec_loss, total_open=total_open,
            symbol_open=sym_open, exposure_pct=exposure_pct,
        )


# ==============================================================================
# SECTION 7: ADAPTIVE LOT SIZER
# ==============================================================================

class AdaptiveLotSizer:
    """
    Huhesabu lot size kwa akili kulingana na balance, confidence, na hali ya soko.

    Mzunguko wa hesabu:
      1. Pata base lot kutoka kwa balance tier
      2. Hesabu risk-based lot (2% rule)
      3. Chagua ndogo zaidi ya hizi mbili
      4. Tumia multipliers za AI:
           × confidence_mult  (ishara kali = lot kubwa)
           × volatility_mult  (volatility kubwa = lot ndogo)
           × session_mult     (kill zone = lot kubwa)
           × streak_mult      (win streak = lot kubwa, loss streak = ndogo)
           × drawdown_mult    (drawdown inayokaribia limit = ndogo)
           × learning_mult    (historia nzuri = lot kubwa)
      5. Clamp kwa min/max salama
    """

    def __init__(self, risk_pct: float = DEFAULT_RISK_PCT,
                  min_lot: float = 0.01, max_lot: float = 2.0):
        self.risk_pct = risk_pct
        self.min_lot  = min_lot
        self.max_lot  = max_lot

    def compute(self,
                balance:        float,
                entry:          float,
                sl:             float,
                symbol:         str,
                confidence:     float,
                signal_score:   float,
                vol_regime:     str           = 'NORMAL',
                session:        str           = 'LONDON',
                kz_active:      bool          = False,
                streak_wins:    int           = 0,
                streak_losses:  int           = 0,
                daily_loss_pct: float         = 0.0,
                learning_boost: float         = 0.0) -> Dict[str, Any]:

        pip = _pip_size(symbol)
        tv  = _tick_val(symbol)

        # ── Step 1: Base lot kutoka balance tier ──────────────────────────────
        base_lot = _base_lot_from_balance(balance)

        # ── Step 2: Risk-based lot (2% ya balance) ────────────────────────────
        sl_pips  = abs(entry - sl) / pip if pip > EPS else 1.0
        risk_usd = balance * self.risk_pct
        # lot = risk_usd / (sl_pips × tick_value_per_lot)
        tv_per_lot = tv * 100  # tick value kwa lot 1.0
        risk_lot = _div(risk_usd, sl_pips * tv_per_lot, base_lot)
        risk_lot = max(self.min_lot, min(risk_lot, self.max_lot))

        # ── Step 3: Chagua ndogo ──────────────────────────────────────────────
        raw_lot = min(base_lot, risk_lot)

        # ── Step 4a: Confidence multiplier ───────────────────────────────────
        # Confidence 0.55 → 0.85, ziada 0.85+ → bonus
        if confidence >= 0.85:   cm = 1.20
        elif confidence >= 0.75: cm = 1.10
        elif confidence >= 0.65: cm = 1.00
        elif confidence >= 0.55: cm = 0.90
        else:                    cm = 0.75

        # ── Step 4b: Volatility multiplier ───────────────────────────────────
        vm = {'LOW': 1.10, 'NORMAL': 1.00, 'HIGH': 0.75,
               'EXPANSION': 0.65, 'NEWS_SPIKE': 0.40,
               'COMPRESSION': 0.90}.get(vol_regime, 1.0)

        # ── Step 4c: Session multiplier ───────────────────────────────────────
        if kz_active:
            sm = 1.15
        elif session in ('LONDON', 'NEW_YORK', 'NY_LONDON_OVL'):
            sm = 1.05
        elif session == 'ASIA':
            sm = 0.90
        else:
            sm = 0.80  # OFF_PEAK

        # ── Step 4d: Streak multiplier ────────────────────────────────────────
        if streak_wins >= 5:    strm = 1.10
        elif streak_wins >= 3:  strm = 1.05
        elif streak_losses >= 4: strm = 0.60
        elif streak_losses >= 3: strm = 0.70
        elif streak_losses >= 2: strm = 0.85
        else:                    strm = 1.00

        # ── Step 4e: Drawdown multiplier ─────────────────────────────────────
        if daily_loss_pct >= MAX_DAILY_LOSS_PCT * 0.90:   dm = 0.50
        elif daily_loss_pct >= MAX_DAILY_LOSS_PCT * 0.70: dm = 0.65
        elif daily_loss_pct >= MAX_DAILY_LOSS_PCT * 0.50: dm = 0.80
        elif daily_loss_pct >= MAX_DAILY_LOSS_PCT * 0.30: dm = 0.90
        else:                                              dm = 1.00

        # ── Step 4f: Signal score multiplier ─────────────────────────────────
        if signal_score >= 88:    scm = 1.12
        elif signal_score >= 75:  scm = 1.05
        elif signal_score >= 62:  scm = 0.98
        elif signal_score >= 50:  scm = 0.88
        else:                     scm = 0.70

        # ── Step 4g: Learning boost multiplier ───────────────────────────────
        lm = 1.0 + (learning_boost * 0.25)  # Max ±8.75%
        lm = _clip(lm, 0.88, 1.15)

        # ── Step 5: Lot ya mwisho ─────────────────────────────────────────────
        final_lot = raw_lot * cm * vm * sm * strm * dm * scm * lm
        final_lot = _round_lot(_clip(final_lot, self.min_lot, self.max_lot), symbol)

        return {
            'lot':               final_lot,
            'base_lot':          round(base_lot, 2),
            'risk_lot':          round(risk_lot, 2),
            'confidence_mult':   round(cm, 3),
            'volatility_mult':   round(vm, 3),
            'session_mult':      round(sm, 3),
            'streak_mult':       round(strm, 3),
            'drawdown_mult':     round(dm, 3),
            'score_mult':        round(scm, 3),
            'learning_mult':     round(lm, 3),
            'sl_pips':           round(sl_pips, 1),
            'risk_usd':          round(final_lot * sl_pips * tv, 2),
            'risk_pct':          round(_div(final_lot * sl_pips * tv, balance) * 100, 2),
        }

# ==============================================================================
# SECTION 8: ENTRY DECISION ENGINE
# ==============================================================================

class EntryDecisionEngine:
    """
    Injini ya uamuzi wa mwisho — GO au NO_GO na sababu kamili.

    Masharti ya GO (yote lazima yatimizwe):
      ✓ Risk Report ipite (hakuna blockers, risk_level LOW au MODERATE)
      ✓ Final Score >= MIN_SIGNAL_SCORE (55.0)
      ✓ Confidence >= MIN_CONFIDENCE_THRESHOLD (0.55)
      ✓ Uwiano R:R >= MIN_RISK_REWARD (1.5)
      ✓ Symbol haijasimamishwa
      ✓ Hakuna emergency stop
      ✓ Positions za symbol hazijafika kikomo

    Masharti ya WAIT (angalia tena baadaye):
      → Volatility ya juu sana lakini ishara ni nzuri
      → Karibu na news event
      → Score kati ya 50-55 (borderline)

    Masharti ya NO_GO:
      → Kila kitu kingine
    """

    def decide(self,
               signal_data: Dict[str, Any],
               final_score: float,
               risk_report: RiskReport,
               lot_data: Dict[str, Any],
               learning_boost: float = 0.0) -> Tuple[Decision, List[str], List[str]]:

        reasoning: List[str] = []
        warnings:  List[str] = list(risk_report.warnings)
        direction  = signal_data.get('direction', '')
        confidence = float(signal_data.get('confidence', 0))
        vol_regime = signal_data.get('volatility_regime', 'NORMAL')
        rr         = float(signal_data.get('rr_ratio', 0))

        # ── Blockers haraka ────────────────────────────────────────────────────
        if risk_report.blockers:
            for b in risk_report.blockers:
                reasoning.append(f"❌ {b}")
            return Decision.NO_GO, reasoning, warnings

        # ── Angalia kila sharti moja kwa moja ─────────────────────────────────

        # Sharti 1: Score ya kutosha
        if final_score < MIN_SIGNAL_SCORE - 5:  # < 50 = NO_GO
            reasoning.append(f"❌ Score {final_score:.1f} ni chini mno (min {MIN_SIGNAL_SCORE})")
            return Decision.NO_GO, reasoning, warnings
        elif final_score < MIN_SIGNAL_SCORE:     # 50-55 = WAIT
            reasoning.append(f"⏳ Score {final_score:.1f} karibu na kiwango — subiri ishara bora")
            return Decision.WAIT, reasoning, warnings
        else:
            reasoning.append(f"✅ Score {final_score:.1f} inapita kiwango")

        # Sharti 2: Confidence
        if confidence < MIN_CONFIDENCE_THRESHOLD:
            reasoning.append(f"❌ Confidence {confidence:.0%} ni ndogo (min {MIN_CONFIDENCE_THRESHOLD:.0%})")
            return Decision.NO_GO, reasoning, warnings
        else:
            reasoning.append(f"✅ Confidence {confidence:.0%}")

        # Sharti 3: R:R ratio
        if rr < MIN_RISK_REWARD:
            reasoning.append(f"❌ R:R {rr:.2f} ni ndogo (min {MIN_RISK_REWARD})")
            return Decision.NO_GO, reasoning, warnings
        else:
            reasoning.append(f"✅ R:R {rr:.2f}")

        # Sharti 4: Risk level
        if risk_report.risk_level == RiskLevel.CRITICAL:
            reasoning.append("❌ Hatari ya hali ya juu sana (CRITICAL)")
            return Decision.NO_GO, reasoning, warnings
        elif risk_report.risk_level == RiskLevel.HIGH:
            reasoning.append("⏳ Hatari ya juu (HIGH) — subiri hali bora")
            return Decision.WAIT, reasoning, warnings
        else:
            reasoning.append(f"✅ Hatari: {risk_report.risk_level.value}")

        # Sharti 5: Volatility
        if vol_regime in ('NEWS_SPIKE',):
            reasoning.append("⏳ NEWS_SPIKE volatility — subiri iwe ya kawaida")
            return Decision.WAIT, reasoning, warnings
        elif vol_regime == 'HIGH':
            warnings.append("⚠️  Volatility ya juu — lot imepunguzwa")

        # Sharti 6: Direction imewekwa
        if not direction:
            reasoning.append("❌ Hakuna mwelekeo wa biashara")
            return Decision.NO_GO, reasoning, warnings
        else:
            reasoning.append(f"✅ Mwelekeo: {direction}")

        # Sharti 7: Learning boost check
        if learning_boost < -0.18:
            reasoning.append(f"⚠️  Historia mbaya ya symbol/session (boost={learning_boost:.3f})")
            warnings.append("Historia inaonyesha matokeo mabaya kwenye hali hii")

        # ── GO ─────────────────────────────────────────────────────────────────
        if final_score >= 88:
            reasoning.append("🏛️  INSTITUTIONAL GRADE signal — GO kamili")
        elif final_score >= 75:
            reasoning.append("💪 STRONG signal — GO")
        else:
            reasoning.append("✅ Signal ya kutosha — GO")

        reasoning.append(f"📦 Lot: {lot_data.get('lot', 0):.2f} "
                          f"(risk: {lot_data.get('risk_pct', 0):.1f}% ya balance)")

        return Decision.GO, reasoning, warnings

# ==============================================================================
# SECTION 9: POSITION INTELLIGENCE ENGINE
# ==============================================================================

class PositionIntelligence:
    """
    Usimamizi wa positions zilizo wazi.
    Inashughulikia: Trailing Stop, Break-Even, Partial Close, Position Monitoring.
    """

    def __init__(self,
                  be_trigger_r:    float = 1.0,
                  partial_r:       float = 2.0,
                  partial_pct:     float = 0.50,
                  trailing_atr:    float = 0.60):
        self.be_trigger_r = be_trigger_r
        self.partial_r    = partial_r
        self.partial_pct  = partial_pct
        self.trailing_atr = trailing_atr

    def check_breakeven(self, trade: TradeRecord,
                         current_price: float) -> Optional[float]:
        """Angalia kama inapaswa kuhamia Break-Even"""
        if trade.breakeven_moved: return None
        sl_dist = abs(trade.entry_price - trade.sl)
        if sl_dist < EPS: return None
        pnl_pips = (current_price - trade.entry_price) if trade.direction == 'BUY' \
                    else (trade.entry_price - current_price)
        r_achieved = _div(pnl_pips, sl_dist)
        if r_achieved >= self.be_trigger_r:
            # Weka SL kwa entry + buffer ndogo (2 pips)
            buf = _pip_size(trade.symbol) * 2
            new_sl = trade.entry_price + buf if trade.direction == 'BUY' \
                      else trade.entry_price - buf
            return new_sl
        return None

    def check_partial_close(self, trade: TradeRecord,
                              current_price: float) -> Optional[float]:
        """Angalia kama inapaswa kufunga sehemu ya position"""
        if trade.partial_closed: return None
        sl_dist  = abs(trade.entry_price - trade.sl)
        if sl_dist < EPS: return None
        pnl_pips = (current_price - trade.entry_price) if trade.direction == 'BUY' \
                    else (trade.entry_price - current_price)
        r_achieved = _div(pnl_pips, sl_dist)
        if r_achieved >= self.partial_r:
            return round(trade.lot_size * self.partial_pct, 2)
        return None

    def compute_trailing_sl(self, trade: TradeRecord,
                              current_price: float,
                              atr: float) -> Optional[float]:
        """Hesabu SL mpya ya trailing stop"""
        trail_dist = atr * self.trailing_atr
        if trade.direction == 'BUY':
            new_sl = current_price - trail_dist
            if new_sl > trade.sl + trail_dist * 0.1:  # Minimum improvement
                return new_sl
        else:
            new_sl = current_price + trail_dist
            if new_sl < trade.sl - trail_dist * 0.1:
                return new_sl
        return None

    def is_stopped_out(self, trade: TradeRecord, current_price: float) -> bool:
        """Angalia kama SL imefikiwa"""
        if trade.direction == 'BUY':  return current_price <= trade.sl
        if trade.direction == 'SELL': return current_price >= trade.sl
        return False

    def tp_reached(self, trade: TradeRecord, current_price: float,
                    tp_level: int = 1) -> bool:
        """Angalia kama TP imefikiwa"""
        tp = {1: trade.tp1, 2: trade.tp2, 3: trade.tp3}.get(tp_level, trade.tp1)
        if trade.direction == 'BUY':  return current_price >= tp
        if trade.direction == 'SELL': return current_price <= tp
        return False

    def compute_current_pnl(self, trade: TradeRecord,
                              current_price: float) -> Tuple[float, float]:
        """Hesabu P&L ya sasa (pips, USD)"""
        pip   = _pip_size(trade.symbol)
        tv    = _tick_val(trade.symbol)
        if trade.direction == 'BUY':
            pips = _div(current_price - trade.entry_price, pip)
        else:
            pips = _div(trade.entry_price - current_price, pip)
        usd = pips * tv * (trade.lot_size / 0.01)
        return round(pips, 1), round(usd, 2)

    def monitor_all(self, trades: List[TradeRecord],
                     price_map: Dict[str, float],
                     atr_map: Dict[str, float]) -> List[Dict[str, Any]]:
        """Angalia positions zote na pata mapendekezo ya kuchukua hatua"""
        actions = []
        for trade in trades:
            if not trade.is_open: continue
            price = price_map.get(trade.symbol)
            if price is None: continue
            atr   = atr_map.get(trade.symbol, _pip_size(trade.symbol) * 10)
            pips, usd = self.compute_current_pnl(trade, price)

            if self.is_stopped_out(trade, price):
                actions.append({'ticket': trade.ticket, 'action': 'SL_HIT',
                                  'symbol': trade.symbol, 'price': price,
                                  'pnl_pips': pips, 'pnl_usd': usd})
                continue

            for tp_n in (1, 2, 3):
                if self.tp_reached(trade, price, tp_n):
                    actions.append({'ticket': trade.ticket, 'action': f'TP{tp_n}_HIT',
                                     'symbol': trade.symbol, 'price': price,
                                     'pnl_pips': pips, 'pnl_usd': usd, 'tp': tp_n})
                    break

            be_sl = self.check_breakeven(trade, price)
            if be_sl:
                actions.append({'ticket': trade.ticket, 'action': 'MOVE_BREAKEVEN',
                                  'symbol': trade.symbol, 'new_sl': be_sl})

            pc_lot = self.check_partial_close(trade, price)
            if pc_lot:
                actions.append({'ticket': trade.ticket, 'action': 'PARTIAL_CLOSE',
                                  'symbol': trade.symbol, 'lot': pc_lot,
                                  'pnl_pips': pips, 'pnl_usd': usd})

            trail_sl = self.compute_trailing_sl(trade, price, atr)
            if trail_sl:
                actions.append({'ticket': trade.ticket, 'action': 'TRAIL_SL',
                                  'symbol': trade.symbol, 'new_sl': trail_sl})

        return actions


# ==============================================================================
# SECTION 10: PERFORMANCE TRACKER
# ==============================================================================

class PerformanceTracker:
    """
    Hufuatilia utendaji kamili kwa kina.
    Inatoa takwimu za: win rate, profit factor, drawdown, Sharpe, expectancy,
    peak equity, streak analysis, utendaji per symbol/session/TF.
    """

    def __init__(self, db_path: str = "nanobot_performance.db"):
        self.db_path = db_path
        self._lock   = threading.Lock()
        self._trades: List[TradeRecord] = []
        self._equity_curve: List[float]  = []
        self._peak_equity: float          = 0.0
        self._setup_db()

    def _setup_db(self):
        try:
            conn = sqlite3.connect(self.db_path)
            conn.execute("""CREATE TABLE IF NOT EXISTS trades (
                ticket       TEXT PRIMARY KEY,
                symbol       TEXT, direction    TEXT, signal_type  TEXT,
                session      TEXT, timeframe    TEXT, lot_size     REAL,
                entry_price  REAL, sl           REAL, tp1          REAL,
                signal_score REAL, confidence   REAL,
                pnl_pips     REAL DEFAULT 0, pnl_usd    REAL DEFAULT 0,
                outcome      TEXT DEFAULT 'OPEN', close_reason TEXT,
                open_time    TEXT, close_time   TEXT,
                htf_bias     TEXT, liquidity_score REAL DEFAULT 0
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS equity_snapshots (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                balance    REAL, equity REAL, timestamp TEXT
            )""")
            conn.commit(); conn.close()
        except Exception as e:
            logger.warning("PerformanceDB setup: %s", e)

    def record_open(self, trade: TradeRecord):
        with self._lock:
            self._trades.append(trade)
            try:
                conn = sqlite3.connect(self.db_path)
                conn.execute("""INSERT OR REPLACE INTO trades
                    (ticket,symbol,direction,signal_type,session,timeframe,lot_size,
                     entry_price,sl,tp1,signal_score,confidence,open_time,htf_bias,liquidity_score)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (trade.ticket, trade.symbol, trade.direction, trade.signal_type,
                     trade.session, trade.timeframe, trade.lot_size,
                     trade.entry_price, trade.sl, trade.tp1,
                     trade.signal_score, trade.confidence,
                     str(trade.open_time), trade.htf_bias, trade.liquidity_score))
                conn.commit(); conn.close()
            except Exception as e:
                logger.debug("Record open: %s", e)

    def record_close(self, trade: TradeRecord):
        with self._lock:
            for t in self._trades:
                if t.ticket == trade.ticket:
                    t.pnl_pips   = trade.pnl_pips
                    t.pnl_usd    = trade.pnl_usd
                    t.close_price= trade.close_price
                    t.close_time = trade.close_time
                    t.status     = TradeStatus.CLOSED
                    t.close_reason = trade.close_reason
                    break
            self._equity_curve.append(trade.pnl_usd)
            try:
                conn = sqlite3.connect(self.db_path)
                outcome = 'WIN' if trade.pnl_usd > 0 else 'LOSS' if trade.pnl_usd < 0 else 'BREAKEVEN'
                conn.execute("""UPDATE trades SET pnl_pips=?, pnl_usd=?, outcome=?,
                    close_reason=?, close_time=? WHERE ticket=?""",
                    (trade.pnl_pips, trade.pnl_usd, outcome,
                     trade.close_reason, str(trade.close_time), trade.ticket))
                conn.commit(); conn.close()
            except Exception as e:
                logger.debug("Record close: %s", e)

    def snapshot_equity(self, balance: float, equity: float):
        self._peak_equity = max(self._peak_equity, equity)
        try:
            conn = sqlite3.connect(self.db_path)
            conn.execute("INSERT INTO equity_snapshots(balance,equity,timestamp) VALUES(?,?,?)",
                         (balance, equity, str(_now())))
            conn.commit(); conn.close()
        except Exception: pass

    def full_report(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        with self._lock:
            closed = [t for t in self._trades
                      if t.status == TradeStatus.CLOSED
                      and (symbol is None or t.symbol == symbol)]
            if not closed:
                return {'trades': 0, 'message': 'Hakuna biashara zilizofungwa bado'}

            wins   = [t for t in closed if t.pnl_usd > 0]
            losses = [t for t in closed if t.pnl_usd < 0]
            be     = [t for t in closed if t.pnl_usd == 0]

            total     = len(closed)
            win_rate  = _div(len(wins), total)
            gross_win = sum(t.pnl_usd for t in wins)
            gross_los = abs(sum(t.pnl_usd for t in losses))
            pf        = _div(gross_win, gross_los, float('inf') if gross_los == 0 else 0)
            net_pnl   = sum(t.pnl_usd for t in closed)

            # Max drawdown
            curve = [t.pnl_usd for t in closed]
            mdd   = self._max_drawdown(curve)

            # Sharpe (simplified daily)
            pnls = np.array(curve)
            sharpe = _div(pnls.mean(), pnls.std(), 0.0) * math.sqrt(252) if len(pnls) > 1 else 0.0

            # Expectancy
            avg_win  = _div(gross_win, max(len(wins), 1))
            avg_loss = _div(gross_los, max(len(losses), 1))
            exp      = (win_rate * avg_win) - ((1 - win_rate) * avg_loss)

            # Per symbol breakdown
            syms: Dict[str, Dict] = defaultdict(lambda: {'wins': 0, 'losses': 0, 'pnl': 0.0})
            for t in closed:
                s = syms[t.symbol]
                if t.pnl_usd > 0: s['wins'] += 1
                else: s['losses'] += 1
                s['pnl'] += t.pnl_usd
            sym_report = {s: {**v, 'win_rate': round(_div(v['wins'], v['wins']+v['losses']), 3)}
                           for s, v in syms.items()}

            # Per session
            sess: Dict[str, Dict] = defaultdict(lambda: {'wins': 0, 'losses': 0, 'pnl': 0.0})
            for t in closed:
                s = sess[t.session]
                if t.pnl_usd > 0: s['wins'] += 1
                else: s['losses'] += 1
                s['pnl'] += t.pnl_usd
            sess_report = {s: {**v, 'win_rate': round(_div(v['wins'], v['wins']+v['losses']), 3)}
                            for s, v in sess.items()}

            # Streak
            streak = self._streak_analysis(curve)

            return {
                'trades':       total,
                'wins':         len(wins),
                'losses':       len(losses),
                'breakeven':    len(be),
                'win_rate':     round(win_rate, 4),
                'net_pnl':      round(net_pnl, 2),
                'gross_win':    round(gross_win, 2),
                'gross_loss':   round(gross_los, 2),
                'profit_factor': round(pf, 3),
                'avg_win':      round(avg_win, 2),
                'avg_loss':     round(avg_loss, 2),
                'expectancy':   round(exp, 2),
                'sharpe':       round(sharpe, 3),
                'max_drawdown': round(mdd, 4),
                'peak_equity':  round(self._peak_equity, 2),
                'by_symbol':    sym_report,
                'by_session':   sess_report,
                'streak':       streak,
                'generated_at': str(_now()),
            }

    def _max_drawdown(self, profits: List[float]) -> float:
        if not profits: return 0.0
        peak = dd = 0.0; running = 0.0
        for p in profits:
            running += p; peak = max(peak, running)
            dd = max(dd, _div(peak - running, peak + EPS))
        return dd

    def _streak_analysis(self, profits: List[float]) -> Dict[str, int]:
        max_win = max_loss = cur_win = cur_loss = 0
        for p in profits:
            if p > 0: cur_win += 1; cur_loss = 0; max_win = max(max_win, cur_win)
            elif p < 0: cur_loss += 1; cur_win = 0; max_loss = max(max_loss, cur_loss)
            else: cur_win = cur_loss = 0
        return {'max_win_streak': max_win, 'max_loss_streak': max_loss,
                 'current_win': cur_win, 'current_loss': cur_loss}

# ==============================================================================
# SECTION 11: MT5 ADAPTOR
# ==============================================================================

class MT5Adaptor:
    """
    Adaptor ya MT5 — kuunganika na broker, kupata data, kutuma amri.
    Inafanya kazi kwa paper mode kama MT5 haipo.
    """

    def __init__(self, login: int = 0, password: str = "",
                  server: str = "", paper_mode: bool = True):
        self.login      = login
        self.password   = password
        self.server     = server
        self.paper_mode = paper_mode or not _MT5
        self._connected = False
        self._balance   = 10000.0
        self._equity    = 10000.0
        self._lock      = threading.Lock()
        self._paper_trades: List[Dict] = []

    def connect(self) -> bool:
        if self.paper_mode:
            self._connected = True
            logger.info("MT5Adaptor: Paper mode imewashwa")
            return True
        if not _MT5:
            logger.warning("MetaTrader5 library haipatikani — paper mode")
            self.paper_mode = True; self._connected = True; return True
        try:
            if not mt5.initialize(login=self.login, password=self.password,
                                   server=self.server):
                logger.error("MT5 initialize failed: %s", mt5.last_error())
                return False
            acc = mt5.account_info()
            if acc:
                self._balance = acc.balance
                self._equity  = acc.equity
            self._connected = True
            logger.info("MT5: Imeunganika (balance=%.2f)", self._balance)
            return True
        except Exception as e:
            logger.error("MT5 connect: %s", e)
            self.paper_mode = True; self._connected = True; return True

    def disconnect(self):
        if _MT5 and not self.paper_mode:
            try: mt5.shutdown()
            except Exception: pass
        self._connected = False

    def get_account_info(self) -> Dict[str, Any]:
        if self.paper_mode:
            return {'balance': self._balance, 'equity': self._equity,
                     'margin': 0.0, 'margin_free': self._equity,
                     'profit': self._equity - self._balance,
                     'leverage': 100, 'server': 'PAPER', 'login': 0}
        if not _MT5: return {}
        try:
            acc = mt5.account_info()
            if acc:
                return {'balance': acc.balance, 'equity': acc.equity,
                         'margin': acc.margin, 'margin_free': acc.margin_free,
                         'profit': acc.profit, 'leverage': acc.leverage,
                         'server': acc.server, 'login': acc.login}
        except Exception as e:
            logger.debug("MT5 account: %s", e)
        return {}

    def get_ohlcv(self, symbol: str, timeframe: str,
                   n_bars: int = 500) -> Optional[pd.DataFrame]:
        """Pata data ya OHLCV kutoka MT5"""
        if self.paper_mode or not _MT5:
            return self._synthetic_ohlcv(symbol, n_bars)
        try:
            tf_map = {'M1': mt5.TIMEFRAME_M1, 'M5': mt5.TIMEFRAME_M5,
                       'M15': mt5.TIMEFRAME_M15, 'M30': mt5.TIMEFRAME_M30,
                       'H1': mt5.TIMEFRAME_H1,   'H4': mt5.TIMEFRAME_H4,
                       'D1': mt5.TIMEFRAME_D1,   'W1': mt5.TIMEFRAME_W1}
            tf    = tf_map.get(timeframe.upper(), mt5.TIMEFRAME_H1)
            rates = mt5.copy_rates_from_pos(symbol, tf, 0, n_bars)
            if rates is None or len(rates) == 0:
                return self._synthetic_ohlcv(symbol, n_bars)
            df = pd.DataFrame(rates)
            df['time'] = pd.to_datetime(df['time'], unit='s')
            return df.rename(columns={'tick_volume': 'tick_volume'})
        except Exception as e:
            logger.debug("MT5 OHLCV: %s", e)
            return self._synthetic_ohlcv(symbol, n_bars)

    def _synthetic_ohlcv(self, symbol: str, n: int = 500) -> pd.DataFrame:
        """Data ya mfano kwa ajili ya paper mode / test"""
        np.random.seed(abs(hash(symbol)) % 2**31)
        base  = {'XAUUSDm': 2350, 'BTCUSDm': 65000, 'USTECm': 18000,
                  'US30m': 40000, 'SP500m': 5200, 'EURUSDm': 1.085,
                  'GBPUSDm': 1.27, 'USDJPYm': 149.5, 'VOLATILITY75': 450}.get(symbol, 1000)
        prices = base + np.cumsum(np.random.randn(n) * base * 0.002)
        noise  = np.random.randn(n) * base * 0.001
        df = pd.DataFrame({
            'time': pd.date_range(end=_now(), periods=n, freq='1h'),
            'open':  prices + noise,
            'high':  prices + np.abs(np.random.randn(n)) * base * 0.003 + 0.1,
            'low':   prices - np.abs(np.random.randn(n)) * base * 0.003 - 0.1,
            'close': prices,
            'tick_volume': np.random.randint(500, 15000, n).astype(float),
            'spread': np.random.uniform(1, 5, n),
        })
        df['high']  = df[['open','high','close']].max(axis=1)
        df['low']   = df[['open','low', 'close']].min(axis=1)
        return df

    def get_current_price(self, symbol: str) -> Optional[Dict[str, float]]:
        if self.paper_mode or not _MT5:
            df = self._synthetic_ohlcv(symbol, 2)
            p  = float(df['close'].iloc[-1])
            sp = _pip_size(symbol) * 2
            return {'bid': p, 'ask': p + sp, 'mid': p}
        try:
            tick = mt5.symbol_info_tick(symbol)
            if tick:
                return {'bid': tick.bid, 'ask': tick.ask,
                         'mid': (tick.bid + tick.ask) / 2}
        except Exception as e:
            logger.debug("MT5 price: %s", e)
        return None

    def send_order(self, symbol: str, direction: str,
                    lot: float, price: float, sl: float,
                    tp: float, magic: int = MAGIC_NUMBER,
                    comment: str = "NanoBot") -> Dict[str, Any]:
        """Tuma amri ya biashara"""
        with self._lock:
            if self.paper_mode:
                ticket = f"PAPER_{symbol}_{int(time.time())}"
                self._paper_trades.append({
                    'ticket': ticket, 'symbol': symbol, 'direction': direction,
                    'lot': lot, 'price': price, 'sl': sl, 'tp': tp,
                    'magic': magic, 'comment': comment,
                    'open_time': str(_now()), 'status': 'OPEN',
                })
                logger.info("📄 PAPER ORDER: %s %s %.2f lots @ %.5f SL=%.5f TP=%.5f",
                             direction, symbol, lot, price, sl, tp)
                return {'success': True, 'ticket': ticket, 'price': price,
                         'retcode': 0, 'comment': 'paper'}
            if not _MT5:
                return {'success': False, 'error': 'MT5 not available'}
            try:
                od = mt5.ORDER_TYPE_BUY if direction == 'BUY' else mt5.ORDER_TYPE_SELL
                req = {
                    'action':   mt5.TRADE_ACTION_DEAL,
                    'symbol':   symbol, 'volume': lot,
                    'type':     od,     'price':  price,
                    'sl':       sl,     'tp':     tp,
                    'deviation': DEFAULT_DEVIATION,
                    'magic':    magic,  'comment': comment,
                    'type_time': mt5.ORDER_TIME_GTC,
                    'type_filling': mt5.ORDER_FILLING_IOC,
                }
                res = mt5.order_send(req)
                if res and res.retcode == mt5.TRADE_RETCODE_DONE:
                    logger.info("✅ MT5 ORDER: %s %s ticket=%d", direction, symbol, res.order)
                    return {'success': True, 'ticket': str(res.order),
                             'price': res.price, 'retcode': res.retcode}
                err = res.comment if res else mt5.last_error()
                logger.error("❌ MT5 ORDER FAILED: %s", err)
                return {'success': False, 'error': str(err),
                         'retcode': res.retcode if res else -1}
            except Exception as e:
                logger.error("MT5 send_order: %s", e)
                return {'success': False, 'error': str(e)}

    def modify_sl_tp(self, ticket: str, new_sl: float,
                      new_tp: Optional[float] = None) -> bool:
        """Badilisha SL na/au TP"""
        if self.paper_mode:
            for t in self._paper_trades:
                if t['ticket'] == ticket:
                    t['sl'] = new_sl
                    if new_tp: t['tp'] = new_tp
                    return True
            return False
        if not _MT5: return False
        try:
            pos = mt5.positions_get(ticket=int(ticket))
            if not pos: return False
            p = pos[0]
            req = {
                'action':   mt5.TRADE_ACTION_SLTP,
                'position': p.ticket,
                'sl': new_sl,
                'tp': new_tp if new_tp else p.tp,
            }
            res = mt5.order_send(req)
            return res is not None and res.retcode == mt5.TRADE_RETCODE_DONE
        except Exception as e:
            logger.debug("MT5 modify: %s", e)
            return False

    def close_position(self, ticket: str, lot: Optional[float] = None,
                        symbol: Optional[str] = None) -> bool:
        """Funga position"""
        if self.paper_mode:
            for t in self._paper_trades:
                if t['ticket'] == ticket:
                    t['status'] = 'CLOSED'
                    return True
            return False
        if not _MT5: return False
        try:
            pos = mt5.positions_get(ticket=int(ticket))
            if not pos: return False
            p = pos[0]
            close_type = mt5.ORDER_TYPE_SELL if p.type == 0 else mt5.ORDER_TYPE_BUY
            tick = mt5.symbol_info_tick(p.symbol)
            if not tick: return False
            price = tick.bid if close_type == mt5.ORDER_TYPE_SELL else tick.ask
            vol   = lot if lot else p.volume
            req   = {
                'action':   mt5.TRADE_ACTION_DEAL,
                'position': p.ticket, 'symbol': p.symbol,
                'volume': vol, 'type': close_type, 'price': price,
                'deviation': DEFAULT_DEVIATION,
                'type_filling': mt5.ORDER_FILLING_IOC,
            }
            res = mt5.order_send(req)
            return res is not None and res.retcode == mt5.TRADE_RETCODE_DONE
        except Exception as e:
            logger.debug("MT5 close: %s", e)
            return False

    def get_open_positions(self) -> List[Dict]:
        if self.paper_mode:
            return [t for t in self._paper_trades if t.get('status') == 'OPEN']
        if not _MT5: return []
        try:
            pos = mt5.positions_get() or []
            return [{'ticket': str(p.ticket), 'symbol': p.symbol,
                      'direction': 'BUY' if p.type == 0 else 'SELL',
                      'lot': p.volume, 'price': p.price_open,
                      'sl': p.sl, 'tp': p.tp, 'profit': p.profit,
                      'magic': p.magic} for p in pos]
        except Exception as e:
            logger.debug("MT5 positions: %s", e)
            return []

    def update_balance_from_mt5(self):
        acc = self.get_account_info()
        if acc:
            self._balance = acc.get('balance', self._balance)
            self._equity  = acc.get('equity',  self._equity)

# ==============================================================================
# SECTION 12: DERIV WEBSOCKET ADAPTOR (VOLATILITY75)
# ==============================================================================

class DerivAdaptor:
    """
    Adaptor ya Deriv WebSocket kwa VOLATILITY75.
    Inatumia asyncio/websockets kupata data ya kweli ya tick.
    Inafanya kazi kwa paper mode bila WebSocket.
    """

    WS_URL = DERIV_WS_URL

    def __init__(self, app_id: str = "1089", paper_mode: bool = True):
        self.app_id     = app_id
        self.paper_mode = paper_mode or not _WS
        self._tick_cache: Dict[str, float] = {}
        self._ohlcv_cache: Dict[str, pd.DataFrame] = {}
        self._lock = threading.Lock()

    def get_current_price(self, symbol: str = "VOLATILITY75") -> Optional[float]:
        with self._lock:
            return self._tick_cache.get(symbol)

    def get_ohlcv_sync(self, symbol: str = "VOLATILITY75",
                        n_bars: int = 500) -> pd.DataFrame:
        """Pata OHLCV synchronously — paper mode kwa default"""
        with self._lock:
            if symbol in self._ohlcv_cache:
                return self._ohlcv_cache[symbol].copy()
        return self._synthetic_v75(n_bars)

    def _synthetic_v75(self, n: int = 500) -> pd.DataFrame:
        """Data ya mfano ya V75"""
        np.random.seed(42)
        prices = 450.0 + np.cumsum(np.random.randn(n) * 2.5)
        noise  = np.random.randn(n) * 0.5
        df = pd.DataFrame({
            'time':        pd.date_range(end=_now(), periods=n, freq='1min'),
            'open':        prices + noise,
            'high':        prices + np.abs(np.random.randn(n)) * 5 + 0.5,
            'low':         prices - np.abs(np.random.randn(n)) * 5 - 0.5,
            'close':       prices,
            'tick_volume': np.random.randint(100, 5000, n).astype(float),
            'spread':      np.ones(n) * 0.5,
        })
        df['high']  = df[['open','high','close']].max(axis=1)
        df['low']   = df[['open','low', 'close']].min(axis=1)
        return df

    async def _fetch_ticks_async(self, symbol: str = "R_75", duration: int = 10):
        """Async: Pata ticks za kweli kutoka Deriv"""
        if not _WS or self.paper_mode: return
        try:
            async with websockets.connect(self.WS_URL, ping_timeout=30) as ws:
                await ws.send(json.dumps({"ticks": symbol, "subscribe": 1}))
                for _ in range(duration):
                    msg = await asyncio.wait_for(ws.recv(), timeout=5)
                    data = json.loads(msg)
                    if 'tick' in data:
                        tick = data['tick']
                        price = float(tick.get('quote', 0))
                        if price > 0:
                            with self._lock:
                                self._tick_cache['VOLATILITY75'] = price
        except Exception as e:
            logger.debug("Deriv WS: %s", e)

    def update_ticks(self, symbol: str = "R_75", duration: int = 10):
        """Run tick update kwa thread mpya"""
        if not _WS or self.paper_mode: return
        try:
            loop = asyncio.new_event_loop()
            t = threading.Thread(
                target=lambda: loop.run_until_complete(
                    self._fetch_ticks_async(symbol, duration)),
                daemon=True)
            t.start()
        except Exception as e:
            logger.debug("Deriv update: %s", e)


# ==============================================================================
# SECTION 13: NANOBOT ADAPTOR — THE BRAIN (UBONGO MKUU)
# ==============================================================================

class NanoBotAdaptor:
    """
    ============================================================================
    NanoBotAdaptor — Ubongo Mkuu wa Mfumo Wote
    ============================================================================

    Ndiye mkuu anayeunganisha kila kitu:
      ✓ AdaptiveLearningEngine  — kujifunza kutoka kwa matokeo
      ✓ SignalScoringEngine     — kupima ishara kwa kina
      ✓ RiskAssessor            — tathmini ya hatari 12-layer
      ✓ EntryDecisionEngine     — uamuzi wa mwisho GO/NO_GO
      ✓ AdaptiveLotSizer        — lot size kwa akili
      ✓ PositionIntelligence    — usimamizi wa positions
      ✓ MT5Adaptor              — muunganiko na MT5
      ✓ DerivAdaptor            — muunganiko na VOLATILITY75
      ✓ PerformanceTracker      — takwimu kamili
      ✓ STRUCTURE_ENGINE        — ishara za muundo wa soko
      ✓ LIQUIDITY_ENGINE        — muktadha wa ukwasi
      ✓ mtf_manager             — bias ya timeframe nyingi
      ✓ symbol_info             — taarifa za kina za symbol

    MATUMIZI:
      >>> bot = NanoBotAdaptor(paper_mode=True)
      >>> bot.connect()
      >>> result = bot.process_symbol("XAUUSDm")
      >>> bot.run_forever(symbols=["XAUUSDm", "EURUSDm"])
    """

    def __init__(self,
                  mt5_login:    int  = 0,
                  mt5_password: str  = "",
                  mt5_server:   str  = "",
                  paper_mode:   bool = True,
                  db_dir:       str  = ".",
                  risk_pct:     float = DEFAULT_RISK_PCT,
                  min_score:    float = MIN_SIGNAL_SCORE):
        self.paper_mode = paper_mode
        self.db_dir     = Path(db_dir)
        self.risk_pct   = risk_pct
        self.min_score  = min_score
        self._running   = False
        self._lock      = threading.Lock()

        # ── Sub-engines ────────────────────────────────────────────────────────
        self.learning   = AdaptiveLearningEngine(str(self.db_dir / "nanobot_learning.db"))
        self.scorer     = SignalScoringEngine()
        self.risk       = RiskAssessor()
        self.decision   = EntryDecisionEngine()
        self.lot_sizer  = AdaptiveLotSizer(risk_pct=risk_pct)
        self.position_intel = PositionIntelligence()
        self.performance    = PerformanceTracker(str(self.db_dir / "nanobot_performance.db"))
        self.mt5        = MT5Adaptor(mt5_login, mt5_password, mt5_server, paper_mode)
        self.deriv      = DerivAdaptor(paper_mode=paper_mode)

        # ── STRUCTURE + LIQUIDITY engines ─────────────────────────────────────
        self._structure_engines: Dict[str, Any] = {}
        self._liquidity_engine  = LiquidityEngine(lookback=100) if _LIQ else None
        self._mtf_engine        = MTFManager()                   if _MTF else None

        # ── Symbol states ──────────────────────────────────────────────────────
        self._symbol_states: Dict[str, SymbolState] = {
            s: SymbolState(symbol=s) for s in ACTIVE_SYMBOLS
        }

        # ── Open trades registry ───────────────────────────────────────────────
        self._open_trades: List[TradeRecord] = []

        # ── Account state ──────────────────────────────────────────────────────
        self._account: Dict[str, Any] = {
            'balance':      10000.0,
            'equity':       10000.0,
            'daily_pnl':    0.0,
            'weekly_pnl':   0.0,
            'monthly_pnl':  0.0,
            'emergency_stop': False,
            'last_updated': _now(),
        }
        self._daily_start_balance  = 10000.0
        self._weekly_start_balance = 10000.0
        self._monthly_start_balance= 10000.0
        self._last_day = _now().date()

        logger.info("NanoBotAdaptor imeanzishwa (paper_mode=%s, risk=%.1f%%)",
                     paper_mode, risk_pct * 100)

    # ── Connection ─────────────────────────────────────────────────────────────

    def connect(self) -> bool:
        """Unganika na MT5/Deriv na usasishe hali ya account"""
        ok = self.mt5.connect()
        if ok:
            self._refresh_account()
            logger.info("✅ NanoBot imeunganika (balance=%.2f)", self._account['balance'])
        return ok

    def disconnect(self):
        self.mt5.disconnect()
        self._running = False
        logger.info("NanoBot imekatika")

    def _refresh_account(self):
        """Sasisha taarifa za account kutoka broker"""
        acc = self.mt5.get_account_info()
        if acc:
            today = _now().date()
            if today != self._last_day:
                self._daily_start_balance = self._account['equity']
                self._last_day = today
            eq = acc.get('equity',  self._account['equity'])
            bl = acc.get('balance', self._account['balance'])
            self._account.update({
                'balance':      bl,
                'equity':       eq,
                'daily_pnl':    eq - self._daily_start_balance,
                'weekly_pnl':   eq - self._weekly_start_balance,
                'monthly_pnl':  eq - self._monthly_start_balance,
                'last_updated': _now(),
            })
            # Check emergency drawdown
            dd_pct = abs(_div(self._account['daily_pnl'], bl)) if self._account['daily_pnl'] < 0 else 0
            if dd_pct >= MAX_DAILY_LOSS_PCT:
                self._account['emergency_stop'] = True
                logger.critical("🚨 EMERGENCY STOP: daily drawdown %.1f%%", dd_pct * 100)

    # ── Data Fetching ─────────────────────────────────────────────────────────

    def _get_data(self, symbol: str, tf: str = 'H1',
                   n: int = 500) -> pd.DataFrame:
        """Pata data ya OHLCV kwa symbol na timeframe"""
        if symbol == 'VOLATILITY75':
            return self.deriv.get_ohlcv_sync(symbol, n)
        df = self.mt5.get_ohlcv(symbol, tf, n)
        return df if df is not None and not df.empty else pd.DataFrame()

    def _get_all_tfs(self, symbol: str) -> Dict[str, pd.DataFrame]:
        """Pata data ya timeframes zote muhimu"""
        tfs = {'M15': 300, 'H1': 500, 'H4': 300, 'D1': 200}
        return {tf: self._get_data(symbol, tf, n) for tf, n in tfs.items()}

    # ── Main Processing Pipeline ───────────────────────────────────────────────

    def process_symbol(self, symbol: str,
                        entry_tf: str = 'H1') -> Optional[SignalDecision]:
        """
        Mzunguko kamili wa uchambuzi na uamuzi kwa symbol moja.
        Hii ndiyo 'akili' ya mfumo — hatua zote 13 zinafanyika hapa.
        """
        state = self._symbol_states.get(symbol)
        if state is None: return None

        # ── Hatua 1: Refresh account ───────────────────────────────────────────
        self._refresh_account()
        balance = self._account['balance']
        equity  = self._account['equity']

        # ── Hatua 2: Pata data ─────────────────────────────────────────────────
        all_tfs = self._get_all_tfs(symbol)
        df_entry = all_tfs.get(entry_tf, pd.DataFrame())
        df_h4    = all_tfs.get('H4', pd.DataFrame())
        df_d1    = all_tfs.get('D1', pd.DataFrame())

        if df_entry.empty or len(df_entry) < 50:
            logger.debug("%s: Data haitoshi (%s bars)", symbol, len(df_entry))
            return None

        # ── Hatua 3: STRUCTURE_ENGINE — generate_signal ───────────────────────
        signal_data: Dict[str, Any] = {}
        if _STRUCT:
            try:
                eng = self._get_structure_engine(symbol)
                raw = eng.generate_signal(df_entry, htf_df=df_h4)
                if raw: signal_data = raw.as_dict() if hasattr(raw, 'as_dict') else dict(raw)
            except Exception as e:
                logger.debug("STRUCTURE_ENGINE %s: %s", symbol, e)
        if not signal_data:
            signal_data = self._fallback_signal(symbol, df_entry)

        direction = signal_data.get('direction', '')
        if not direction or direction == 'NONE':
            return None  # Hakuna ishara — kawaida

        # ── Hatua 4: LIQUIDITY_ENGINE — get_snapshot ──────────────────────────
        liq_snap: Dict[str, Any] = {}
        if _LIQ and self._liquidity_engine:
            try:
                liq_snap = self._liquidity_engine.get_snapshot(df_entry)
            except Exception as e:
                logger.debug("LIQUIDITY_ENGINE %s: %s", symbol, e)

        # ── Hatua 5: MTF Bias ──────────────────────────────────────────────────
        htf_bias: Dict[str, Any] = {}
        if _MTF and self._mtf_engine:
            try:
                htf_bias = self._mtf_engine.get_htf_bias(symbol, df_h4) \
                           if hasattr(self._mtf_engine, 'get_htf_bias') else {}
            except Exception as e:
                logger.debug("MTF %s: %s", symbol, e)
        if not htf_bias:
            htf_bias = self._fallback_htf_bias(df_d1, direction)

        # ── Hatua 6: Adaptive Learning Boost ─────────────────────────────────
        session = liq_snap.get('session_highs_lows', {})
        sess_name = session.get('current_session', 'LONDON') if isinstance(session, dict) else 'LONDON'
        sig_type  = signal_data.get('signal_type', 'UNKNOWN')
        learn_boost = self.learning.get_boost(
            symbol=symbol, session=sess_name, signal_type=sig_type,
            timeframe=entry_tf, confidence=float(signal_data.get('confidence', 0.5)),
            direction=direction)

        # ── Hatua 7: Signal Scoring ────────────────────────────────────────────
        final_score = self.scorer.compute(
            signal_data=signal_data, liquidity_snap=liq_snap,
            htf_bias=htf_bias, learning_boost=learn_boost,
            symbol_state=state)

        # ── Hatua 8: Compute SL/TP ────────────────────────────────────────────
        entry_price = float(signal_data.get('entry_price', 0) or
                            df_entry['close'].iloc[-1] if not df_entry.empty else 0)
        sl          = float(signal_data.get('sl', 0) or signal_data.get('stop_loss', 0))
        tp1         = float(signal_data.get('tp1', 0) or signal_data.get('take_profit_1', 0))
        tp2         = float(signal_data.get('tp2', 0) or signal_data.get('take_profit_2', 0))
        tp3         = float(signal_data.get('tp3', 0) or signal_data.get('take_profit_3', 0))

        if not sl or not tp1:
            sl, tp1, tp2, tp3 = self._compute_sl_tp(df_entry, direction, entry_price)

        # Hesabu RR
        sl_d = abs(entry_price - sl) if sl else EPS
        rr   = _div(abs(tp1 - entry_price), sl_d) if tp1 else 0
        signal_data['rr_ratio'] = round(rr, 2)

        # ── Hatua 9: Risk Assessment ──────────────────────────────────────────
        risk_report = self.risk.assess(
            symbol=symbol, direction=direction,
            entry=entry_price, sl=sl, tp1=tp1, lot_size=0.01,
            balance=balance, account=self._account,
            symbol_state=state, open_trades=self._open_trades,
            signal_score=final_score, liquidity_snap=liq_snap)

        # ── Hatua 10: Lot Sizing ──────────────────────────────────────────────
        vol_regime  = liq_snap.get('volatility_regime', 'NORMAL') if liq_snap else 'NORMAL'
        kz_active   = liq_snap.get('kill_zone', {}).get('active', False) if liq_snap else False
        daily_loss  = abs(_div(self._account['daily_pnl'], balance)) \
                      if self._account['daily_pnl'] < 0 else 0
        lot_data    = self.lot_sizer.compute(
            balance=balance, entry=entry_price, sl=sl, symbol=symbol,
            confidence=float(signal_data.get('confidence', 0.55)),
            signal_score=final_score, vol_regime=vol_regime,
            session=sess_name, kz_active=kz_active,
            streak_wins=state.consecutive_wins,
            streak_losses=state.consecutive_losses,
            daily_loss_pct=daily_loss, learning_boost=learn_boost)
        lot_size = lot_data['lot']

        # ── Hatua 11: Entry Decision ──────────────────────────────────────────
        decision_enum, reasoning, warnings = self.decision.decide(
            signal_data=signal_data, final_score=final_score,
            risk_report=risk_report, lot_data=lot_data,
            learning_boost=learn_boost)

        liq_score_v = float(liq_snap.get('liquidity_score', {}).get('score', 50)
                             if isinstance(liq_snap.get('liquidity_score'), dict)
                             else liq_snap.get('liquidity_score', 50)) if liq_snap else 50.0

        sd = SignalDecision(
            symbol=symbol, direction=direction,
            decision=decision_enum, signal_score=float(signal_data.get('confidence', 0) * 100),
            final_score=final_score,
            confidence=float(signal_data.get('confidence', 0.5)),
            lot_size=lot_size, entry_price=entry_price,
            sl=sl, tp1=tp1, tp2=tp2, tp3=tp3,
            risk_level=risk_report.risk_level,
            risk_report=risk_report.__dict__,
            reasoning=reasoning, warnings=warnings,
            learning_boost=learn_boost,
            timestamp=_now(),
        )

        # ── Hatua 12: Execute ──────────────────────────────────────────────────
        if sd.is_executable():
            self._execute_signal(sd, sig_type, entry_tf, sess_name,
                                  liq_score_v, htf_bias)

        self._log_decision(sd)
        return sd

    def _execute_signal(self, sd: SignalDecision, sig_type: str,
                          entry_tf: str, session: str,
                          liq_score: float, htf_bias: Dict):
        """Tekeleza biashara — tuma amri na rekodi"""
        result = self.mt5.send_order(
            symbol=sd.symbol, direction=sd.direction,
            lot=sd.lot_size, price=sd.entry_price,
            sl=sd.sl, tp=sd.tp1,
            comment=f"NanoBot_{sd.symbol}_{sd.direction[:1]}"
        )
        if not result.get('success'):
            logger.error("❌ Order failed: %s", result.get('error'))
            return

        ticket = result['ticket']
        trade  = TradeRecord(
            ticket=ticket, symbol=sd.symbol, direction=sd.direction,
            entry_price=sd.entry_price, sl=sd.sl,
            tp1=sd.tp1, tp2=sd.tp2, tp3=sd.tp3,
            lot_size=sd.lot_size,
            signal_score=sd.final_score,
            confidence=sd.confidence,
            signal_type=sig_type,
            session=session, timeframe=entry_tf,
            status=TradeStatus.OPEN,
            open_time=_now(),
            liquidity_score=liq_score,
            magic=MAGIC_NUMBER,
            risk_report=sd.risk_report,
            htf_bias=str(htf_bias.get('direction', '')),
        )

        with self._lock:
            self._open_trades.append(trade)
            state = self._symbol_states[sd.symbol]
            state.open_positions += 1
            state.last_signal_time = _now()

        self.performance.record_open(trade)
        logger.info("🟢 TRADE OPENED: %s %s %.2f @ %.5f → SL=%.5f TP=%.5f [score=%.1f]",
                     sd.direction, sd.symbol, sd.lot_size,
                     sd.entry_price, sd.sl, sd.tp1, sd.final_score)

    # ── Position Monitoring ────────────────────────────────────────────────────

    def monitor_positions(self):
        """Angalia positions zote na fanya hatua muhimu"""
        if not self._open_trades: return
        price_map: Dict[str, float] = {}
        atr_map:   Dict[str, float] = {}

        for t in self._open_trades:
            if not t.is_open: continue
            tick = self.mt5.get_current_price(t.symbol)
            if tick:
                price_map[t.symbol] = tick.get('mid', tick.get('bid', 0))
            df = self._get_data(t.symbol, 'H1', 50)
            if not df.empty:
                atr_series = df['high'] - df['low']
                atr_map[t.symbol] = float(atr_series.tail(14).mean())

        actions = self.position_intel.monitor_all(
            self._open_trades, price_map, atr_map)

        for action in actions:
            ticket = action['ticket']
            act    = action['action']

            if act in ('SL_HIT', 'TP1_HIT', 'TP2_HIT', 'TP3_HIT'):
                self._close_trade_by_action(ticket, action)

            elif act == 'MOVE_BREAKEVEN':
                if self.mt5.modify_sl_tp(ticket, action['new_sl']):
                    t = self._find_trade(ticket)
                    if t:
                        t.sl = action['new_sl']
                        t.breakeven_moved = True
                        t.status = TradeStatus.BREAKEVEN
                        logger.info("🔒 BE: %s %s SL→%.5f", t.symbol, t.direction, t.sl)

            elif act == 'TRAIL_SL':
                if self.mt5.modify_sl_tp(ticket, action['new_sl']):
                    t = self._find_trade(ticket)
                    if t: t.sl = action['new_sl']

            elif act == 'PARTIAL_CLOSE':
                t = self._find_trade(ticket)
                if t:
                    lot = action['lot']
                    if self.mt5.close_position(ticket, lot=lot, symbol=t.symbol):
                        t.lot_size = round(t.lot_size - lot, 2)
                        t.partial_closed = True
                        logger.info("✂️  PARTIAL: %s closed %.2f lots", t.symbol, lot)

    def _close_trade_by_action(self, ticket: str, action: Dict):
        t = self._find_trade(ticket)
        if not t: return
        if self.mt5.close_position(ticket, symbol=t.symbol):
            price = action.get('price', t.entry_price)
            t.close_price  = price
            t.close_time   = _now()
            t.status       = TradeStatus.CLOSED
            t.close_reason = action['action']
            pip = _pip_size(t.symbol)
            tv  = _tick_val(t.symbol)
            if t.direction == 'BUY':
                t.pnl_pips = _div(price - t.entry_price, pip)
            else:
                t.pnl_pips = _div(t.entry_price - price, pip)
            t.pnl_usd = t.pnl_pips * tv * (t.lot_size / 0.01)

            with self._lock:
                state = self._symbol_states.get(t.symbol)
                if state:
                    state.open_positions = max(0, state.open_positions - 1)
                    if t.pnl_usd > 0:
                        state.wins += 1
                        state.consecutive_wins  += 1
                        state.consecutive_losses = 0
                    elif t.pnl_usd < 0:
                        state.losses += 1
                        state.consecutive_losses += 1
                        state.consecutive_wins   = 0
                    state.daily_pnl += t.pnl_usd
                    state.total_pnl += t.pnl_usd
                self._account['daily_pnl']   += t.pnl_usd
                self._account['weekly_pnl']  += t.pnl_usd
                self._account['monthly_pnl'] += t.pnl_usd

            self.performance.record_close(t)
            self.learning.record_outcome(t)
            emoji = "✅" if t.pnl_usd > 0 else "❌"
            logger.info("%s CLOSED: %s %s %.1f pips / $%.2f [%s]",
                         emoji, t.symbol, t.direction,
                         t.pnl_pips, t.pnl_usd, t.close_reason)

    def _find_trade(self, ticket: str) -> Optional[TradeRecord]:
        for t in self._open_trades:
            if t.ticket == ticket: return t
        return None

    def _get_structure_engine(self, symbol: str) -> Any:
        if symbol not in self._structure_engines:
            if _STRUCT:
                self._structure_engines[symbol] = StructureEngine(symbol)
            else:
                self._structure_engines[symbol] = None
        return self._structure_engines[symbol]

    def _fallback_signal(self, symbol: str,
                          df: pd.DataFrame) -> Dict[str, Any]:
        """Ishara ya msingi kama STRUCTURE_ENGINE haipo"""
        if df.empty: return {}
        close = df['close']
        e20   = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
        e50   = float(close.ewm(span=50, adjust=False).mean().iloc[-1])
        e200  = float(close.ewm(span=200, adjust=False).mean().iloc[-1]) if len(df) >= 200 else e50
        cp    = float(close.iloc[-1])
        if cp > e20 > e50 > e200:
            dir_ = 'BUY'; conf = 0.60
        elif cp < e20 < e50 < e200:
            dir_ = 'SELL'; conf = 0.60
        else:
            return {}
        return {'direction': dir_, 'confidence': conf,
                 'strength': 'MODERATE', 'signal_type': 'EMA_TREND',
                 'entry_price': cp, 'sl': 0, 'tp1': 0}

    def _fallback_htf_bias(self, df: pd.DataFrame, direction: str) -> Dict:
        if df.empty: return {'direction': 'NEUTRAL', 'strength': 0.5}
        cp  = float(df['close'].iloc[-1])
        e50 = float(df['close'].ewm(span=50, adjust=False).mean().iloc[-1]) if len(df) >= 50 else cp
        if cp > e50 * 1.001:
            d = 'BULLISH'; s = 0.65
        elif cp < e50 * 0.999:
            d = 'BEARISH'; s = 0.65
        else:
            d = 'NEUTRAL'; s = 0.5
        return {'direction': d, 'strength': s}

    def _compute_sl_tp(self, df: pd.DataFrame, direction: str,
                        entry: float) -> Tuple[float, float, float, float]:
        """Hesabu SL/TP kulingana na ATR"""
        if df.empty or entry == 0:
            return 0.0, 0.0, 0.0, 0.0
        atr = float((df['high'] - df['low']).tail(14).mean())
        if direction == 'BUY':
            sl  = entry - atr * 1.0
            tp1 = entry + atr * 1.5
            tp2 = entry + atr * 2.5
            tp3 = entry + atr * 4.0
        else:
            sl  = entry + atr * 1.0
            tp1 = entry - atr * 1.5
            tp2 = entry - atr * 2.5
            tp3 = entry - atr * 4.0
        return round(sl, 8), round(tp1, 8), round(tp2, 8), round(tp3, 8)

    def _log_decision(self, sd: SignalDecision):
        icon = {'GO': '🟢', 'NO_GO': '🔴', 'WAIT': '🟡', 'EMERGENCY': '🚨'}.get(sd.decision.value, '⚪')
        logger.info("%s %s | %s %s | Score=%.1f | Lot=%.2f | R:R=%.2f",
                     icon, sd.symbol, sd.direction, sd.decision.value,
                     sd.final_score, sd.lot_size,
                     _div(abs(sd.tp1 - sd.entry_price), abs(sd.entry_price - sd.sl) + EPS))

    # ── Multi-Symbol Scanner ───────────────────────────────────────────────────

    def scan_all_symbols(self, symbols: Optional[List[str]] = None,
                          entry_tf: str = 'H1') -> Dict[str, Optional[SignalDecision]]:
        """Scan symbols zote kwa wakati mmoja kwa kutumia threads"""
        targets = symbols or ACTIVE_SYMBOLS
        results: Dict[str, Optional[SignalDecision]] = {}
        lock    = threading.Lock()

        def _run(sym: str):
            try:
                sd = self.process_symbol(sym, entry_tf)
                with lock: results[sym] = sd
            except Exception as e:
                logger.error("Scan %s: %s", sym, e)
                with lock: results[sym] = None

        threads = [threading.Thread(target=_run, args=(s,), daemon=True) for s in targets]
        for t in threads: t.start()
        for t in threads: t.join(timeout=120)
        return results

    # ── Main Loop ─────────────────────────────────────────────────────────────

    def run_cycle(self, symbols: Optional[List[str]] = None) -> Dict:
        """Endesha mzunguko mmoja kamili"""
        self._refresh_account()
        # Monitor positions zilizo wazi kwanza
        self.monitor_positions()
        # Scan ishara mpya
        decisions = self.scan_all_symbols(symbols)
        # Muhtasari
        go_count = sum(1 for d in decisions.values()
                        if d and d.decision == Decision.GO)
        return {
            'decisions': {s: (d.decision.value if d else None)
                           for s, d in decisions.items()},
            'go_count':  go_count,
            'balance':   self._account['balance'],
            'equity':    self._account['equity'],
            'open_trades': len([t for t in self._open_trades if t.is_open]),
            'timestamp': str(_now()),
        }

    def run_forever(self, symbols: Optional[List[str]] = None,
                     interval: int = 60):
        """Endesha bot kwa muda wote"""
        self._running = True
        logger.info("🤖 NanoBot imeanza mzunguko wa kudumu (interval=%ds)", interval)
        while self._running:
            try:
                summary = self.run_cycle(symbols)
                logger.info("📊 Cycle: GO=%d | Positions=%d | Balance=%.2f",
                              summary['go_count'],
                              summary['open_trades'],
                              summary['balance'])
                time.sleep(interval)
            except KeyboardInterrupt:
                logger.info("Bot imesimama na mtumiaji")
                break
            except Exception as e:
                logger.error("Cycle error: %s", e)
                time.sleep(interval)
        self._running = False

    def stop(self):
        self._running = False

    # ── Reports & Utils ────────────────────────────────────────────────────────

    def get_performance_report(self,
                                 symbol: Optional[str] = None) -> Dict:
        return self.performance.full_report(symbol)

    def get_learning_report(self) -> Dict:
        return self.learning.get_stats_report()

    def get_symbol_states(self) -> Dict[str, Dict]:
        return {s: {
            'open': st.open_positions, 'wins': st.wins, 'losses': st.losses,
            'win_rate': round(st.win_rate, 3),
            'consec_wins': st.consecutive_wins,
            'consec_losses': st.consecutive_losses,
            'daily_pnl': round(st.daily_pnl, 2),
            'suspended': st.suspended,
        } for s, st in self._symbol_states.items()}

    def emergency_stop_all(self, reason: str = "Manual emergency stop"):
        """Funga positions zote na simama biashara"""
        self._account['emergency_stop'] = True
        self._running = False
        for trade in self._open_trades:
            if trade.is_open:
                self.mt5.close_position(trade.ticket, symbol=trade.symbol)
                trade.status = TradeStatus.CLOSED
                trade.close_reason = f"EMERGENCY: {reason}"
        logger.critical("🚨 EMERGENCY STOP: %s — Positions zote zimefungwa", reason)

    def suspend_symbol(self, symbol: str, reason: str = "Manual suspension"):
        state = self._symbol_states.get(symbol)
        if state:
            state.suspended = True
            state.suspend_reason = reason
            logger.warning("⏸️  %s imesimamishwa: %s", symbol, reason)

    def resume_symbol(self, symbol: str):
        state = self._symbol_states.get(symbol)
        if state:
            state.suspended = False
            state.suspend_reason = ""
            logger.info("▶️  %s imeanza tena", symbol)


# ==============================================================================
# SECTION 14: PUBLIC API (module-level functions)
# ==============================================================================

_default_bot: Optional[NanoBotAdaptor] = None
_api_lock = threading.Lock()

def get_bot(paper_mode: bool = True) -> NanoBotAdaptor:
    global _default_bot
    with _api_lock:
        if _default_bot is None:
            _default_bot = NanoBotAdaptor(paper_mode=paper_mode)
            _default_bot.connect()
    return _default_bot

def process_symbol(symbol: str, paper_mode: bool = True) -> Optional[SignalDecision]:
    """API: Changanua symbol moja na pata uamuzi"""
    return get_bot(paper_mode).process_symbol(symbol)

def scan_all(paper_mode: bool = True) -> Dict:
    """API: Scan symbols zote 9"""
    return get_bot(paper_mode).scan_all_symbols()

def get_performance(symbol: Optional[str] = None,
                     paper_mode: bool = True) -> Dict:
    """API: Ripoti ya utendaji"""
    return get_bot(paper_mode).get_performance_report(symbol)

def get_learning(paper_mode: bool = True) -> Dict:
    """API: Ripoti ya kujifunza"""
    return get_bot(paper_mode).get_learning_report()

def compute_lot(balance: float, entry: float, sl: float,
                 symbol: str = "EURUSDm",
                 confidence: float = 0.65,
                 signal_score: float = 70.0) -> Dict:
    """API: Hesabu lot size peke yake (kwa majaribio)"""
    sizer = AdaptiveLotSizer()
    return sizer.compute(balance, entry, sl, symbol, confidence, signal_score)

def assess_risk(symbol: str, direction: str, entry: float, sl: float,
                 tp1: float, balance: float = 10000.0) -> Dict:
    """API: Tathmini ya hatari peke yake"""
    assessor  = RiskAssessor()
    state     = SymbolState(symbol=symbol)
    account   = {'balance': balance, 'equity': balance,
                  'daily_pnl': 0, 'weekly_pnl': 0, 'monthly_pnl': 0,
                  'emergency_stop': False}
    report    = assessor.assess(symbol, direction, entry, sl, tp1,
                                  0.01, balance, account, state, [])
    return {'passed': report.passed, 'risk_level': report.risk_level.value,
             'score': report.score, 'checks': report.checks,
             'warnings': report.warnings, 'blockers': report.blockers}

# ==============================================================================
# SECTION 15: SELF-TEST
# ==============================================================================

def _run_self_test():
    print("\n" + "="*70)
    print("  ADAPTOR.PY — SELF-TEST (NanoBot AI Central Intelligence)")
    print("="*70)

    passed = 0; failed = 0

    def _test(name: str, fn):
        nonlocal passed, failed
        try:
            r = fn()
            info = ""
            if isinstance(r, dict):   info = f"keys={list(r.keys())[:3]}..."
            elif isinstance(r, (SignalDecision, RiskReport)): info = f"type={type(r).__name__}"
            elif isinstance(r, float): info = f"val={r:.4f}"
            elif isinstance(r, str):   info = f"val={r}"
            elif r is None:            info = "val=None (no signal)"
            else:                      info = f"type={type(r).__name__}"
            print(f"  [OK] {name:<45} {info}")
            passed += 1
        except Exception as e:
            print(f"  [!!] {name:<45} ERROR: {e}")
            failed += 1

    # ── Test Data ──────────────────────────────────────────────────────────────
    np.random.seed(42)
    n = 500
    prices = 2350 + np.cumsum(np.random.randn(n) * 5)
    noise  = np.random.randn(n) * 1.5
    df = pd.DataFrame({
        'time':        pd.date_range(end=_now(), periods=n, freq='1h'),
        'open':        prices + noise,
        'high':        prices + np.abs(np.random.randn(n)) * 8 + 1.0,
        'low':         prices - np.abs(np.random.randn(n)) * 8 - 1.0,
        'close':       prices,
        'tick_volume': np.random.randint(500, 15000, n).astype(float),
        'spread':      np.random.uniform(0.1, 0.5, n),
    })
    df['high'] = df[['open','high','close']].max(axis=1)
    df['low']  = df[['open','low', 'close']].min(axis=1)

    # ── Utility Tests ──────────────────────────────────────────────────────────
    _test("base_lot_from_balance(500)",  lambda: _base_lot_from_balance(500))
    _test("base_lot_from_balance(10000)",lambda: _base_lot_from_balance(10000))
    _test("pip_size(XAUUSDm)",          lambda: _pip_size("XAUUSDm"))
    _test("round_lot(0.0375, EURUSDm)", lambda: _round_lot(0.0375, "EURUSDm"))
    _test("compute_sl_tp(synthetic)",   lambda: None)  # via NanoBotAdaptor below

    # ── AdaptiveLearningEngine ─────────────────────────────────────────────────
    learning = AdaptiveLearningEngine(db_path=":memory:")
    _test("AdaptiveLearning.__init__",  lambda: learning)

    # Rekodi trade ya mfano
    fake_trade = TradeRecord(
        ticket="T001", symbol="XAUUSDm", direction="BUY",
        entry_price=2350, sl=2340, tp1=2365, tp2=2375, tp3=2390,
        lot_size=0.05, signal_score=75.0, confidence=0.72,
        signal_type="OB_RETEST", session="LONDON", timeframe="H1",
        status=TradeStatus.CLOSED, pnl_usd=120.0, pnl_pips=120.0,
        open_time=_now(), close_time=_now(), close_reason="TP1_HIT",
    )
    _test("AdaptiveLearning.record_outcome",
          lambda: learning.record_outcome(fake_trade))
    _test("AdaptiveLearning.get_boost",
          lambda: learning.get_boost("XAUUSDm", "LONDON", "OB_RETEST", "H1", 0.72, "BUY"))
    _test("AdaptiveLearning.get_symbol_win_rate",
          lambda: learning.get_symbol_win_rate("XAUUSDm"))
    _test("AdaptiveLearning.get_stats_report",
          lambda: learning.get_stats_report())

    # ── SignalScoringEngine ────────────────────────────────────────────────────
    scorer = SignalScoringEngine()
    sig_data = {'direction': 'BUY', 'confidence': 0.72, 'strength': 'STRONG',
                 'signal_type': 'OB_RETEST'}
    liq_snap = {'liquidity_score': {'score': 68, 'quality': 'GOOD'},
                 'sweeps': {'BUY': True, 'SELL': False},
                 'order_flow_shift': {'direction': 'BULLISH'},
                 'confluence': {'score': 72, 'direction': 'BULLISH'},
                 'order_blocks': {'nearest_bull_ob': {'high': 2355, 'low': 2350}},
                 'fvg': {'nearest_bull_fvg': {'gap_high': 2360}},
                 'kill_zone': {'active': True, 'activity_score': 0.85},
                 'session_highs_lows': {'current_session': 'LONDON'},
                 'volatility_regime': 'NORMAL'}
    htf_bias = {'direction': 'BULLISH', 'strength': 0.75}
    state    = SymbolState(symbol="XAUUSDm")
    _test("SignalScorer.compute",   lambda: scorer.compute(sig_data, liq_snap, htf_bias, 0.1, state))
    _test("SignalScorer.grade(75)", lambda: scorer.grade(75.0))
    _test("SignalScorer.grade(90)", lambda: scorer.grade(90.0))

    # ── RiskAssessor ──────────────────────────────────────────────────────────
    assessor = RiskAssessor()
    account  = {'balance': 10000, 'equity': 9800, 'daily_pnl': -50.0,
                  'weekly_pnl': -50.0, 'monthly_pnl': -50.0, 'emergency_stop': False}
    _test("RiskAssessor.assess (normal)",
          lambda: assessor.assess("XAUUSDm", "BUY", 2350, 2340, 2365,
                                    0.05, 10000, account, state, [], 70.0, liq_snap))
    account_dd = dict(account); account_dd['daily_pnl'] = -700.0
    _test("RiskAssessor.assess (high DD)",
          lambda: assessor.assess("XAUUSDm", "BUY", 2350, 2340, 2365,
                                    0.05, 10000, account_dd, state, [], 70.0, liq_snap))

    # ── AdaptiveLotSizer ──────────────────────────────────────────────────────
    sizer = AdaptiveLotSizer()
    _test("LotSizer.compute (normal)",
          lambda: sizer.compute(10000, 2350, 2340, "XAUUSDm", 0.72, 75.0))
    _test("LotSizer.compute (kill zone)",
          lambda: sizer.compute(5000, 1.085, 1.080, "EURUSDm", 0.68, 68.0,
                                  'NORMAL', 'LONDON', True, 2, 0, 0.01, 0.15))
    _test("LotSizer.compute (V75)",
          lambda: sizer.compute(1000, 450, 445, "VOLATILITY75", 0.60, 62.0))

    # ── EntryDecisionEngine ───────────────────────────────────────────────────
    dec_eng  = EntryDecisionEngine()
    risk_rep = assessor.assess("XAUUSDm", "BUY", 2350, 2340, 2365,
                                  0.05, 10000, account, state, [], 72.0, liq_snap)
    lot_data = sizer.compute(10000, 2350, 2340, "XAUUSDm", 0.72, 75.0)
    sig_data2 = {**sig_data, 'rr_ratio': 1.8, 'volatility_regime': 'NORMAL'}
    _test("EntryDecision.decide (GO)",
          lambda: dec_eng.decide(sig_data2, 75.0, risk_rep, lot_data, 0.10))
    sig_low = {'direction': 'BUY', 'confidence': 0.40, 'strength': 'WEAK',
                'signal_type': 'EMA', 'rr_ratio': 0.8, 'volatility_regime': 'NORMAL'}
    _test("EntryDecision.decide (NO_GO)",
          lambda: dec_eng.decide(sig_low, 35.0, risk_rep, lot_data, 0.0))

    # ── PositionIntelligence ──────────────────────────────────────────────────
    pi = PositionIntelligence()
    trade_open = TradeRecord(
        ticket="T002", symbol="XAUUSDm", direction="BUY",
        entry_price=2350, sl=2340, tp1=2368, tp2=2380, tp3=2400,
        lot_size=0.05, signal_score=75.0, confidence=0.72,
        signal_type="OB_RETEST", session="LONDON", timeframe="H1",
        status=TradeStatus.OPEN, open_time=_now(),
    )
    _test("PositionIntel.check_breakeven",
          lambda: pi.check_breakeven(trade_open, 2362.0))
    _test("PositionIntel.check_partial_close",
          lambda: pi.check_partial_close(trade_open, 2372.0))
    _test("PositionIntel.compute_trailing_sl",
          lambda: pi.compute_trailing_sl(trade_open, 2365.0, 8.0))
    _test("PositionIntel.is_stopped_out",
          lambda: pi.is_stopped_out(trade_open, 2338.0))
    _test("PositionIntel.compute_pnl",
          lambda: pi.compute_current_pnl(trade_open, 2360.0))
    _test("PositionIntel.monitor_all",
          lambda: pi.monitor_all([trade_open], {"XAUUSDm": 2365.0}, {"XAUUSDm": 8.0}))

    # ── PerformanceTracker ────────────────────────────────────────────────────
    perf = PerformanceTracker(":memory:")
    perf.record_open(fake_trade)
    fake_trade2 = TradeRecord(
        ticket="T003", symbol="EURUSDm", direction="SELL",
        entry_price=1.085, sl=1.090, tp1=1.078, tp2=1.072, tp3=1.065,
        lot_size=0.10, signal_score=68.0, confidence=0.65,
        signal_type="MSS_SELL", session="NY", timeframe="H1",
        status=TradeStatus.CLOSED, pnl_usd=-45.0, pnl_pips=-45.0,
        open_time=_now(), close_time=_now(), close_reason="SL_HIT",
    )
    perf.record_close(fake_trade)
    perf.record_open(fake_trade2)
    perf.record_close(fake_trade2)
    _test("PerformancTracker.full_report",   lambda: perf.full_report())
    _test("PerformancTracker.per_symbol",    lambda: perf.full_report("XAUUSDm"))

    # ── MT5 Adaptor (paper mode) ───────────────────────────────────────────────
    mt5a = MT5Adaptor(paper_mode=True)
    _test("MT5Adaptor.connect",           lambda: mt5a.connect())
    _test("MT5Adaptor.get_account_info",  lambda: mt5a.get_account_info())
    _test("MT5Adaptor.get_ohlcv",         lambda: mt5a.get_ohlcv("XAUUSDm", "H1", 100))
    _test("MT5Adaptor.get_current_price", lambda: mt5a.get_current_price("XAUUSDm"))
    _test("MT5Adaptor.send_order",        lambda: mt5a.send_order("XAUUSDm", "BUY", 0.05,
                                                    2350, 2340, 2368))
    _test("MT5Adaptor.get_open_positions",lambda: mt5a.get_open_positions())

    # ── Deriv Adaptor ─────────────────────────────────────────────────────────
    deriv = DerivAdaptor(paper_mode=True)
    _test("DerivAdaptor.get_ohlcv_sync",  lambda: deriv.get_ohlcv_sync("VOLATILITY75", 200))

    # ── NanoBotAdaptor (paper mode, full pipeline) ────────────────────────────
    bot = NanoBotAdaptor(paper_mode=True)
    _test("NanoBotAdaptor.connect",       lambda: bot.connect())
    _test("NanoBotAdaptor.process_symbol (XAUUSDm)",
          lambda: bot.process_symbol("XAUUSDm"))
    _test("NanoBotAdaptor.process_symbol (EURUSDm)",
          lambda: bot.process_symbol("EURUSDm"))
    _test("NanoBotAdaptor.process_symbol (VOLATILITY75)",
          lambda: bot.process_symbol("VOLATILITY75"))
    _test("NanoBotAdaptor.scan_all_symbols",
          lambda: bot.scan_all_symbols(["XAUUSDm", "EURUSDm"]))
    _test("NanoBotAdaptor.get_symbol_states",
          lambda: bot.get_symbol_states())
    _test("NanoBotAdaptor.get_performance_report",
          lambda: bot.get_performance_report())
    _test("NanoBotAdaptor.get_learning_report",
          lambda: bot.get_learning_report())

    # ── Public API ────────────────────────────────────────────────────────────
    _test("API: compute_lot",    lambda: compute_lot(10000, 2350, 2340, "XAUUSDm"))
    _test("API: assess_risk",    lambda: assess_risk("XAUUSDm", "BUY", 2350, 2340, 2368, 10000))

    # ── Muhtasari ─────────────────────────────────────────────────────────────
    print("\n" + "="*70)
    total = passed + failed
    print(f"  Matokeo: {passed}/{total} PASSED"
          + (f"  ❌ {failed} FAILED" if failed else "  ✓ ALL PASSED"))
    print("="*70)

    # ── Decision validation ───────────────────────────────────────────────────
    score_high = scorer.compute(sig_data, liq_snap, htf_bias, 0.2, state)
    score_low  = scorer.compute({'direction':'BUY','confidence':0.40,'strength':'WEAK','signal_type':'TEST'},
                                 {}, {}, -0.2, state)
    print(f"\n  Score ya ishara NZURI:  {score_high:.1f} [{scorer.grade(score_high)}]")
    print(f"  Score ya ishara MBAYA:  {score_low:.1f} [{scorer.grade(score_low)}]")
    print(f"\n  Lot kwa balance $1,000:  {_base_lot_from_balance(1000):.2f} lots")
    print(f"  Lot kwa balance $5,000:  {_base_lot_from_balance(5000):.2f} lots")
    print(f"  Lot kwa balance $25,000: {_base_lot_from_balance(25000):.2f} lots")
    print("="*70 + "\n")


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]

    if not args or args[0] == "test":
        _run_self_test()

    elif args[0] == "run" and len(args) >= 2:
        syms = args[1:]
        bot  = NanoBotAdaptor(paper_mode=True)
        bot.connect()
        result = bot.run_cycle(syms)
        print(json.dumps(result, indent=2, default=str))

    elif args[0] == "lot":
        bal = float(args[1]) if len(args) > 1 else 10000
        print(f"Balance ${bal:.0f} → Base Lot: {_base_lot_from_balance(bal):.2f}")

    elif args[0] == "scan":
        bot = NanoBotAdaptor(paper_mode=True)
        bot.connect()
        decisions = bot.scan_all_symbols()
        for sym, d in decisions.items():
            if d:
                print(f"  {sym}: {d.decision.value} | Score={d.final_score:.1f} "
                      f"| {d.direction} | Lot={d.lot_size}")

    else:
        print("MATUMIZI:")
        print("  python ADAPTOR.py test")
        print("  python ADAPTOR.py scan")
        print("  python ADAPTOR.py run XAUUSDm EURUSDm")
        print("  python ADAPTOR.py lot 5000")

# ==============================================================================
# MWISHO WA ADAPTOR.PY
# ==============================================================================
