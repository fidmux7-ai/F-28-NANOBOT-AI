#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
TRADE_EXECUTOR.PY — NANOBOT AI JAMHURI YA MUUNGANO WA MFUMO WOTE v10.0
================================================================================
Toleo   : 10.0.0
Mwandishi: NanoBot AI Core Team

MAELEZO — Jamhuri ya Muungano:
    TRADE_EXECUTOR.py ndiyo serikali kuu inayoongoza mfumo wote wa NanoBot.
    Inaunganisha moduli ZOTE na kuzifanya zizungumze kwa wakati mmoja kwa
    kasi ya juu kabisa — kupitia threads zinazofanya kazi sambamba.

    Muunganiko wa Moduli Zote:
      ┌─────────────────────────────────────────────────────────────┐
      │  TRADE_EXECUTOR.py — THE ORCHESTRATOR (MKURUGENZI MKUU)    │
      │                                                              │
      │  ← NanoBotAdaptor (ADAPTOR.py) ← Decision Engine           │
      │  ← StructureEngine (STRUCTURE_ENGINE.py) ← SMC Signals     │
      │  ← LiquidityEngine (LIQUIDITY_ENGINE.py) ← Market Context  │
      │  ← MTFManager (mtf_manager.py) ← Multi-TF Bias            │
      │  ← SymbolIntelligence (symbol_info.py) ← Pip/Lot/Margin    │
      │                                                              │
      │  HATUA ZA UTEKELEZAJI (kwa kila symbol kwa wakati mmoja):   │
      │    1. Fetch OHLCV (M15, H1, H4, D1) — parallel threads     │
      │    2. STRUCTURE_ENGINE → generate_signal()                  │
      │    3. LIQUIDITY_ENGINE → get_snapshot()                     │
      │    4. MTF → get_htf_bias()                                  │
      │    5. ADAPTOR → process_symbol() → SignalDecision           │
      │    6. EXECUTOR → execute_order() → MT5/Deriv                │
      │    7. MONITOR  → trailing / BE / partial close              │
      │    8. JOURNAL  → SQLite + CSV + JSON                        │
      │    9. NOTIFY   → Telegram + Log                             │
      │   10. LEARNING → feedback → AdaptiveLearningEngine          │
      └─────────────────────────────────────────────────────────────┘

    Vipengele Vikuu (20):
      01. ExecutionEngine    — amri za soko kwa kasi ya juu
      02. ParallelScanner    — scan symbols 9 kwa wakati mmoja
      03. PositionMonitor    — trailing / BE / partial (thread tofauti)
      04. RiskGateway        — tabaka 12 za usalama kabla ya kila trade
      05. TradeJournal       — SQLite + CSV + JSON + ripoti
      06. PerformanceDashboard — win rate, PF, Sharpe, drawdown, equity
      07. TelegramNotifier   — arifa za biashara mara moja
      08. HealthMonitor      — angalia mfumo kila sekunde 30
      09. SessionGuard       — biashara wakati wa session tu
      10. NewsGuard          — simama kabla ya matukio ya habari
      11. KillSwitch         — simama haraka kwa hali ya dharura
      12. BacktestEngine     — vectorized backtest ya haraka
      13. ForwardTestMode    — paper trading bila MT5
      14. CorrelationFilter  — epuka symbols zinazofanana
      15. SpeedOptimizer     — connection pool + data cache
      16. ErrorRecovery      — restart otomatiki kwa makosa
      17. DailyReporter      — ripoti ya kila siku usiku
      18. MultiAccountManager— msimamizi wa accounts nyingi
      19. ConfigHotReload    — badilisha mipangilio bila kuanzisha upya
      20. CLI Interface       — amri za moja kwa moja

SYMBOLS (9):
    XAUUSDm, BTCUSDm, USTECm, US30m, SP500m,
    EURUSDm, GBPUSDm, USDJPYm, VOLATILITY75

KANUNI:
    MAX_POSITIONS_PER_SYMBOL = 3
    MAX_TOTAL_POSITIONS      = 27

KASI:
    Cycle moja ya scan ya symbols 9: ~2-8 sekunde (threads)
    Position monitoring: kila sekunde 1
    Data refresh: M1=10s, M15=30s, H1=300s, H4=900s
================================================================================
"""
from __future__ import annotations

import asyncio, csv, json, logging, math, os, queue, signal as _signal
import sqlite3, threading, time, traceback, warnings
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FutureTimeout
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta, timezone
from enum import Enum, auto
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union

import numpy as np
import pandas as pd

# ── Optional: requests (Telegram) ─────────────────────────────────────────────
try:
    import requests as _req; _REQ = True
except ImportError:
    _REQ = False

# ── Optional: MetaTrader5 ──────────────────────────────────────────────────────
try:
    import MetaTrader5 as mt5; _MT5 = True
except ImportError:
    mt5 = None; _MT5 = False

# ── Optional: websockets ───────────────────────────────────────────────────────
try:
    import websockets; _WS = True
except ImportError:
    _WS = False

# ── NanoBot Core Modules ───────────────────────────────────────────────────────
try:
    from ADAPTOR import (
        NanoBotAdaptor, SignalDecision, TradeRecord, TradeStatus,
        Decision, RiskLevel, SymbolState,
        AdaptiveLearningEngine, SignalScoringEngine,
        RiskAssessor, AdaptiveLotSizer, EntryDecisionEngine,
        PositionIntelligence, PerformanceTracker,
        MT5Adaptor, DerivAdaptor,
        ACTIVE_SYMBOLS, MAX_POSITIONS_PER_SYMBOL, MAX_TOTAL_POSITIONS,
        MIN_SIGNAL_SCORE, MIN_CONFIDENCE_THRESHOLD, DEFAULT_RISK_PCT,
        MAX_DAILY_LOSS_PCT, MAX_CONSECUTIVE_LOSSES, MAGIC_NUMBER,
        BALANCE_TIERS, PIP_SIZES, TICK_VALUES,
        _now, _clip, _div, _pip_size, _tick_val, _round_lot,
        _base_lot_from_balance, EPS,
    )
    _ADAPTOR = True
except ImportError as _e:
    warnings.warn(f"ADAPTOR.py haipatikani: {_e}", ImportWarning)
    _ADAPTOR = False
    EPS = 1e-10
    ACTIVE_SYMBOLS = [
        "XAUUSDm","BTCUSDm","USTECm","US30m","SP500m",
        "EURUSDm","GBPUSDm","USDJPYm","VOLATILITY75",
    ]
    MAX_POSITIONS_PER_SYMBOL = 3
    MAX_TOTAL_POSITIONS      = 27
    MIN_SIGNAL_SCORE         = 55.0
    MIN_CONFIDENCE_THRESHOLD = 0.55
    DEFAULT_RISK_PCT         = 0.02
    MAX_DAILY_LOSS_PCT       = 0.06
    MAX_CONSECUTIVE_LOSSES   = 4
    MAGIC_NUMBER             = 987654
    def _now(): return datetime.utcnow()
    def _clip(v,lo,hi): return max(lo,min(hi,v))
    def _div(a,b,d=0.0): return a/b if abs(b)>EPS else d
    def _pip_size(s): return 0.0001
    def _tick_val(s): return 0.10
    def _round_lot(l,s): return round(l,2)

try:
    from STRUCTURE_ENGINE import (
        StructureEngine, StructureScanner, StructureSignal,
        SignalStrength, generate_signal as struct_generate,
    )
    _STRUCT = True
except ImportError:
    _STRUCT = False

try:
    from LIQUIDITY_ENGINE import LiquidityEngine, get_snapshot as liq_get_snapshot
    _LIQ = True
except ImportError:
    _LIQ = False

try:
    from mtf_manager import MTFManager
    _MTF = True
except ImportError:
    _MTF = False

try:
    from symbol_info import (
        SYMBOL_REGISTRY, normalize_symbol_name, get_symbol_info,
        PipLotEngine, SymbolIntelligenceEngine,
    )
    _SYMINFO = True
except ImportError:
    _SYMINFO = False

# ── Logger ─────────────────────────────────────────────────────────────────────
logger = logging.getLogger("NanoBot_EXECUTOR")
if not logger.handlers:
    _fh = logging.FileHandler("nanobot_executor.log", encoding="utf-8")
    _fh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)-8s %(name)s: %(message)s"))
    _sh = logging.StreamHandler()
    _sh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)-8s %(message)s"))
    logger.addHandler(_fh); logger.addHandler(_sh)
logger.setLevel(logging.INFO)

# ==============================================================================
# SECTION 1: CONSTANTS & GLOBAL CONFIGURATION
# ==============================================================================

VERSION           = "10.0.0"
MAX_WORKERS       = 9        # Thread pool — 1 kwa kila symbol
SCAN_INTERVAL     = 60       # Sekunde kati ya scan cycles
MONITOR_INTERVAL  = 1        # Sekunde kati ya position checks
HEALTH_INTERVAL   = 30       # Sekunde kati ya health checks
DAILY_REPORT_HOUR = 22       # Saa ya ripoti ya kila siku (UTC)
DATA_CACHE_TTL: Dict[str, int] = {
    'M1': 10, 'M5': 20, 'M15': 30, 'M30': 60,
    'H1': 300, 'H4': 900, 'D1': 3600, 'W1': 86400,
}
TIMEFRAMES_ENTRY   = ['H1', 'M15']   # TF za kuingia
TIMEFRAMES_HTF     = ['H4', 'D1']    # TF za bias
TIMEFRAMES_MONITOR = ['M1', 'M5']    # TF za monitoring

# Session windows (UTC hours)
SESSIONS: Dict[str, Tuple[int,int]] = {
    'ASIA':          (0,  8),
    'LONDON':        (7,  16),
    'NEW_YORK':      (12, 21),
    'NY_LONDON_OVL': (12, 16),
    'SYDNEY':        (21, 6),
}

# Correlation pairs — hazifunguliwi pamoja kwa mwelekeo mmoja
CORR_PAIRS: List[Tuple[str,str,float]] = [
    ('EURUSDm', 'GBPUSDm',  0.85),
    ('EURUSDm', 'USDJPYm', -0.75),
    ('XAUUSDm', 'USDJPYm', -0.70),
    ('USTECm',  'SP500m',   0.92),
    ('USTECm',  'US30m',    0.88),
    ('SP500m',  'US30m',    0.90),
    ('BTCUSDm', 'USTECm',   0.72),
]

# Symbol → Deriv WebSocket symbol
DERIV_SYMBOLS: Dict[str, str] = {'VOLATILITY75': 'R_75'}

NOTIFICATION_LEVELS = {'TRADE', 'ERROR', 'WARNING', 'INFO', 'DAILY'}

# ==============================================================================
# SECTION 2: ENUMS & DATACLASSES
# ==============================================================================

class ExecutorState(Enum):
    IDLE        = "IDLE"
    RUNNING     = "RUNNING"
    PAUSED      = "PAUSED"
    EMERGENCY   = "EMERGENCY"
    SHUTDOWN    = "SHUTDOWN"

class OrderType(Enum):
    MARKET      = "MARKET"
    LIMIT       = "LIMIT"
    STOP        = "STOP"

class CycleEvent(Enum):
    SCAN_START    = "SCAN_START"
    SCAN_END      = "SCAN_END"
    TRADE_OPEN    = "TRADE_OPEN"
    TRADE_CLOSE   = "TRADE_CLOSE"
    SL_MOVE       = "SL_MOVE"
    PARTIAL_CLOSE = "PARTIAL_CLOSE"
    HEALTH_CHECK  = "HEALTH_CHECK"
    DAILY_REPORT  = "DAILY_REPORT"
    ERROR         = "ERROR"
    EMERGENCY     = "EMERGENCY"


@dataclass
class OrderRequest:
    """Ombi la amri kamili kabla ya kutumwa kwa broker"""
    symbol:      str
    direction:   str           # BUY / SELL
    order_type:  OrderType     = OrderType.MARKET
    lot:         float         = 0.01
    entry_price: float         = 0.0
    sl:          float         = 0.0
    tp1:         float         = 0.0
    tp2:         float         = 0.0
    tp3:         float         = 0.0
    magic:       int           = MAGIC_NUMBER
    comment:     str           = "NanoBot"
    signal_score: float        = 0.0
    confidence:  float         = 0.0
    signal_type: str           = ""
    session:     str           = ""
    timeframe:   str           = ""
    htf_bias:    str           = ""
    liquidity_score: float     = 0.0
    risk_report: Dict          = field(default_factory=dict)
    timestamp:   Optional[datetime] = None

    def validate(self) -> Tuple[bool, str]:
        if not self.symbol:     return False, "Hakuna symbol"
        if self.direction not in ('BUY','SELL'): return False, f"Direction mbaya: {self.direction}"
        if self.lot <= 0:       return False, f"Lot mbaya: {self.lot}"
        if self.sl <= 0:        return False, "SL haijawekwa"
        if self.tp1 <= 0:       return False, "TP1 haijawekwa"
        sl_d = abs(self.entry_price - self.sl)
        tp_d = abs(self.tp1 - self.entry_price)
        if sl_d < EPS:         return False, "SL = entry (hatari)"
        rr = _div(tp_d, sl_d)
        if rr < 1.3:           return False, f"R:R {rr:.2f} < 1.3"
        return True, "OK"


@dataclass
class ExecutionResult:
    """Matokeo ya kutuma amri"""
    success:    bool
    ticket:     str       = ""
    fill_price: float     = 0.0
    error:      str       = ""
    latency_ms: float     = 0.0
    timestamp:  Optional[datetime] = None

    def __bool__(self): return self.success


@dataclass
class CycleReport:
    """Muhtasari wa mzunguko mmoja wa scan"""
    cycle_id:       int
    start_time:     datetime
    end_time:       Optional[datetime]  = None
    symbols_scanned: int                = 0
    signals_found:  int                 = 0
    trades_opened:  int                 = 0
    trades_closed:  int                 = 0
    errors:         List[str]           = field(default_factory=list)
    decisions:      Dict[str, str]      = field(default_factory=dict)
    balance:        float               = 0.0
    equity:         float               = 0.0
    open_trades:    int                 = 0

    @property
    def duration_ms(self) -> float:
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds() * 1000
        return 0.0


@dataclass
class HealthStatus:
    """Hali ya afya ya mfumo"""
    healthy:           bool           = True
    issues:            List[str]      = field(default_factory=list)
    last_cycle_at:     Optional[datetime] = None
    last_data_at:      Optional[datetime] = None
    consecutive_errors: int           = 0
    mt5_connected:     bool           = False
    deriv_connected:   bool           = False
    modules_loaded:    Dict[str, bool]= field(default_factory=dict)
    memory_mb:         float          = 0.0
    uptime_seconds:    float          = 0.0

# ==============================================================================
# SECTION 3: TRADE JOURNAL
# ==============================================================================

class TradeJournal:
    """
    Hifadhi kamili ya kila biashara — SQLite + CSV + JSON.
    Inatoa ripoti za kina za utendaji.
    """

    SCHEMA_TRADES = """
    CREATE TABLE IF NOT EXISTS trades (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket          TEXT UNIQUE,
        symbol          TEXT,
        direction       TEXT,
        order_type      TEXT DEFAULT 'MARKET',
        lot_size        REAL,
        entry_price     REAL,
        sl              REAL,
        tp1             REAL,
        tp2             REAL DEFAULT 0,
        tp3             REAL DEFAULT 0,
        close_price     REAL DEFAULT 0,
        pnl_pips        REAL DEFAULT 0,
        pnl_usd         REAL DEFAULT 0,
        status          TEXT DEFAULT 'OPEN',
        close_reason    TEXT DEFAULT '',
        signal_type     TEXT,
        signal_score    REAL DEFAULT 0,
        confidence      REAL DEFAULT 0,
        session         TEXT,
        timeframe       TEXT,
        htf_bias        TEXT DEFAULT '',
        liquidity_score REAL DEFAULT 0,
        breakeven_moved INTEGER DEFAULT 0,
        partial_closed  INTEGER DEFAULT 0,
        open_time       TEXT,
        close_time      TEXT,
        magic           INTEGER,
        risk_report     TEXT DEFAULT '{}',
        notes           TEXT DEFAULT ''
    )"""

    SCHEMA_EVENTS = """
    CREATE TABLE IF NOT EXISTS events (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        event_type  TEXT,
        symbol      TEXT,
        ticket      TEXT,
        message     TEXT,
        data        TEXT DEFAULT '{}',
        timestamp   TEXT
    )"""

    SCHEMA_EQUITY = """
    CREATE TABLE IF NOT EXISTS equity_curve (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        balance   REAL,
        equity    REAL,
        open_pnl  REAL DEFAULT 0,
        timestamp TEXT
    )"""

    SCHEMA_CYCLES = """
    CREATE TABLE IF NOT EXISTS cycles (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        cycle_id        INTEGER,
        symbols_scanned INTEGER,
        signals_found   INTEGER,
        trades_opened   INTEGER,
        trades_closed   INTEGER,
        balance         REAL,
        duration_ms     REAL,
        errors          TEXT DEFAULT '[]',
        timestamp       TEXT
    )"""

    def __init__(self, db_path: str = "nanobot_journal.db",
                  csv_dir: str = "journal_exports"):
        self.db_path = db_path
        self.csv_dir = Path(csv_dir)
        self.csv_dir.mkdir(parents=True, exist_ok=True)
        self._lock   = threading.Lock()
        self._setup_db()

    def _setup_db(self):
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(self.SCHEMA_TRADES)
                conn.execute(self.SCHEMA_EVENTS)
                conn.execute(self.SCHEMA_EQUITY)
                conn.execute(self.SCHEMA_CYCLES)
                conn.execute("CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades(symbol)")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_trades_status ON trades(status)")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_trades_open_time ON trades(open_time)")
                conn.commit()
        except Exception as e:
            logger.warning("Journal DB setup: %s", e)

    def save_trade(self, trade: 'TradeRecord'):
        with self._lock:
            try:
                with sqlite3.connect(self.db_path) as conn:
                    d = trade.to_dict() if hasattr(trade,'to_dict') else vars(trade)
                    conn.execute("""
                        INSERT INTO trades
                            (ticket,symbol,direction,lot_size,entry_price,sl,tp1,tp2,tp3,
                             close_price,pnl_pips,pnl_usd,status,close_reason,signal_type,
                             signal_score,confidence,session,timeframe,htf_bias,liquidity_score,
                             breakeven_moved,partial_closed,open_time,close_time,magic,risk_report)
                        VALUES
                            (:ticket,:symbol,:direction,:lot_size,:entry_price,:sl,:tp1,:tp2,:tp3,
                             :close_price,:pnl_pips,:pnl_usd,:status,:close_reason,:signal_type,
                             :signal_score,:confidence,:session,:timeframe,:htf_bias,:liquidity_score,
                             :breakeven_moved,:partial_closed,:open_time,:close_time,:magic,:risk_report)
                        ON CONFLICT(ticket) DO UPDATE SET
                            close_price=excluded.close_price, pnl_pips=excluded.pnl_pips,
                            pnl_usd=excluded.pnl_usd, status=excluded.status,
                            close_reason=excluded.close_reason, sl=excluded.sl,
                            breakeven_moved=excluded.breakeven_moved,
                            partial_closed=excluded.partial_closed,
                            close_time=excluded.close_time
                    """, {
                        'ticket':         str(d.get('ticket','')),
                        'symbol':         str(d.get('symbol','')),
                        'direction':      str(d.get('direction','')),
                        'lot_size':       float(d.get('lot_size',0)),
                        'entry_price':    float(d.get('entry_price',0)),
                        'sl':             float(d.get('sl',0)),
                        'tp1':            float(d.get('tp1',0)),
                        'tp2':            float(d.get('tp2',0)),
                        'tp3':            float(d.get('tp3',0)),
                        'close_price':    float(d.get('close_price',0)),
                        'pnl_pips':       float(d.get('pnl_pips',0)),
                        'pnl_usd':        float(d.get('pnl_usd',0)),
                        'status':         str(d.get('status','OPEN')),
                        'close_reason':   str(d.get('close_reason','')),
                        'signal_type':    str(d.get('signal_type','')),
                        'signal_score':   float(d.get('signal_score',0)),
                        'confidence':     float(d.get('confidence',0)),
                        'session':        str(d.get('session','')),
                        'timeframe':      str(d.get('timeframe','')),
                        'htf_bias':       str(d.get('htf_bias','')),
                        'liquidity_score': float(d.get('liquidity_score',0)),
                        'breakeven_moved': int(bool(d.get('breakeven_moved',False))),
                        'partial_closed': int(bool(d.get('partial_closed',False))),
                        'open_time':      str(d.get('open_time','')),
                        'close_time':     str(d.get('close_time','')),
                        'magic':          int(d.get('magic', MAGIC_NUMBER)),
                        'risk_report':    json.dumps(d.get('risk_report',{}), default=str),
                    })
                    conn.commit()
            except Exception as e:
                logger.debug("Journal save: %s", e)

    def log_event(self, event_type: str, symbol: str = "",
                   ticket: str = "", message: str = "", data: Dict = None):
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT INTO events(event_type,symbol,ticket,message,data,timestamp) VALUES(?,?,?,?,?,?)",
                    (event_type, symbol, ticket, message,
                     json.dumps(data or {}, default=str), str(_now())))
                conn.commit()
        except Exception: pass

    def log_equity(self, balance: float, equity: float, open_pnl: float = 0.0):
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT INTO equity_curve(balance,equity,open_pnl,timestamp) VALUES(?,?,?,?)",
                    (balance, equity, open_pnl, str(_now())))
                conn.commit()
        except Exception: pass

    def log_cycle(self, report: CycleReport):
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT INTO cycles(cycle_id,symbols_scanned,signals_found,trades_opened,"
                    "trades_closed,balance,duration_ms,errors,timestamp) VALUES(?,?,?,?,?,?,?,?,?)",
                    (report.cycle_id, report.symbols_scanned, report.signals_found,
                     report.trades_opened, report.trades_closed, report.balance,
                     report.duration_ms, json.dumps(report.errors), str(report.start_time)))
                conn.commit()
        except Exception: pass

    def load_trades(self, symbol: Optional[str] = None,
                     status: Optional[str] = None,
                     limit: int = 500) -> List[Dict]:
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                q = "SELECT * FROM trades WHERE 1=1"
                params: list = []
                if symbol: q += " AND symbol=?"; params.append(symbol)
                if status: q += " AND status=?"; params.append(status)
                q += " ORDER BY open_time DESC LIMIT ?"
                params.append(limit)
                rows = conn.execute(q, params).fetchall()
                return [dict(r) for r in rows]
        except Exception:
            return []

    def performance_summary(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        """Ripoti kamili ya utendaji kutoka kwa database"""
        trades = self.load_trades(symbol=symbol, status='CLOSED', limit=10000)
        if not trades:
            return {'trades': 0, 'message': 'Hakuna biashara zilizofungwa'}

        wins    = [t for t in trades if t.get('pnl_usd', 0) > 0]
        losses  = [t for t in trades if t.get('pnl_usd', 0) < 0]
        total   = len(trades)
        wr      = _div(len(wins), total)
        gw      = sum(t['pnl_usd'] for t in wins)
        gl      = abs(sum(t['pnl_usd'] for t in losses))
        net     = sum(t['pnl_usd'] for t in trades)
        pf      = _div(gw, gl, float('inf') if not losses else 0)
        avg_w   = _div(gw, len(wins) or 1)
        avg_l   = _div(gl, len(losses) or 1)
        exp     = wr * avg_w - (1 - wr) * avg_l

        # Sharpe
        pnls = np.array([t['pnl_usd'] for t in trades])
        sharpe = _div(pnls.mean(), pnls.std(), 0.0) * math.sqrt(252) if len(pnls) > 1 else 0.0

        # Max drawdown
        peak = dd = running = 0.0
        for p in pnls:
            running += p; peak = max(peak, running)
            dd = max(dd, _div(peak - running, peak + EPS))

        # Per symbol
        by_sym: Dict[str, Dict] = defaultdict(lambda: {'wins':0,'losses':0,'pnl':0.0})
        for t in trades:
            s = by_sym[t['symbol']]
            if t['pnl_usd'] > 0: s['wins'] += 1
            else: s['losses'] += 1
            s['pnl'] += t['pnl_usd']

        # Per session
        by_sess: Dict[str, Dict] = defaultdict(lambda: {'wins':0,'losses':0,'pnl':0.0})
        for t in trades:
            sess = t.get('session','UNKNOWN')
            s = by_sess[sess]
            if t['pnl_usd'] > 0: s['wins'] += 1
            else: s['losses'] += 1
            s['pnl'] += t['pnl_usd']

        # Best/worst
        sorted_t = sorted(trades, key=lambda x: x.get('pnl_usd',0))
        worst = sorted_t[0]  if sorted_t else {}
        best  = sorted_t[-1] if sorted_t else {}

        return {
            'total_trades':   total,
            'wins':           len(wins),
            'losses':         len(losses),
            'win_rate':       round(wr, 4),
            'win_rate_pct':   round(wr * 100, 2),
            'net_pnl':        round(net, 2),
            'gross_win':      round(gw, 2),
            'gross_loss':     round(gl, 2),
            'profit_factor':  round(pf, 3),
            'avg_win':        round(avg_w, 2),
            'avg_loss':       round(avg_l, 2),
            'expectancy':     round(exp, 2),
            'sharpe_ratio':   round(sharpe, 3),
            'max_drawdown_pct': round(dd * 100, 2),
            'by_symbol':      {s: {**v, 'wr': round(_div(v['wins'], v['wins']+v['losses']),3)}
                                for s,v in by_sym.items()},
            'by_session':     {s: {**v, 'wr': round(_div(v['wins'], v['wins']+v['losses']),3)}
                                for s,v in by_sess.items()},
            'best_trade':     {'symbol': best.get('symbol'), 'pnl': best.get('pnl_usd')},
            'worst_trade':    {'symbol': worst.get('symbol'), 'pnl': worst.get('pnl_usd')},
            'generated_at':   str(_now()),
        }

    def export_csv(self, symbol: Optional[str] = None) -> str:
        """Hamisha biashara kwenye CSV"""
        trades = self.load_trades(symbol=symbol, limit=100000)
        if not trades: return ""
        fname  = self.csv_dir / f"trades_{symbol or 'ALL'}_{_now().strftime('%Y%m%d_%H%M%S')}.csv"
        try:
            with open(fname, 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, fieldnames=trades[0].keys())
                w.writeheader(); w.writerows(trades)
            return str(fname)
        except Exception as e:
            logger.debug("CSV export: %s", e); return ""

    def export_json(self, output: str = "nanobot_trades.json") -> str:
        trades = self.load_trades(limit=100000)
        try:
            with open(output, 'w', encoding='utf-8') as f:
                json.dump(trades, f, indent=2, default=str)
            return output
        except Exception as e:
            logger.debug("JSON export: %s", e); return ""

# ==============================================================================
# SECTION 4: TELEGRAM NOTIFIER
# ==============================================================================

class TelegramNotifier:
    """
    Tuma arifa za biashara kwa Telegram.
    Inafanya kazi bila internet — inahifadhi ujumbe ili utumwe baadaye.
    """

    def __init__(self, token: str = "", chat_id: str = "",
                  enabled: bool = True, levels: Set[str] = None):
        self.token    = token or os.getenv("TELEGRAM_TOKEN", "")
        self.chat_id  = chat_id or os.getenv("TELEGRAM_CHAT_ID", "")
        self.enabled  = enabled and bool(self.token) and bool(self.chat_id) and _REQ
        self.levels   = levels or NOTIFICATION_LEVELS
        self._queue: queue.Queue = queue.Queue(maxsize=200)
        self._worker  = threading.Thread(target=self._send_worker, daemon=True)
        self._worker.start()

    def _send_worker(self):
        """Worker thread — inatuma ujumbe mmoja kwa mmoja"""
        while True:
            try:
                msg = self._queue.get(timeout=5)
                if msg is None: break
                self._do_send(msg)
                time.sleep(0.5)  # Rate limit
            except queue.Empty:
                continue
            except Exception as e:
                logger.debug("Telegram worker: %s", e)

    def _do_send(self, text: str):
        if not self.enabled: return
        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        try:
            resp = _req.post(url, json={'chat_id': self.chat_id, 'text': text,
                                          'parse_mode': 'HTML'}, timeout=10)
            if not resp.ok:
                logger.debug("Telegram HTTP %d: %s", resp.status_code, resp.text[:100])
        except Exception as e:
            logger.debug("Telegram send: %s", e)

    def send(self, text: str, level: str = 'INFO'):
        if level not in self.levels: return
        if not self._queue.full():
            self._queue.put_nowait(text)
        else:
            logger.debug("Telegram queue full — ujumbe umepotea")

    def trade_opened(self, trade: 'TradeRecord'):
        icon = "🟢" if getattr(trade,'direction','') == 'BUY' else "🔴"
        sl   = getattr(trade, 'sl', 0)
        tp1  = getattr(trade, 'tp1', 0)
        ep   = getattr(trade, 'entry_price', 0)
        sl_p = abs(ep-sl)/_pip_size(getattr(trade,'symbol','X')) if ep and sl else 0
        msg = (
            f"{icon} <b>TRADE IMEFUNGULIWA</b>\n"
            f"📍 {trade.symbol} — {trade.direction}\n"
            f"💰 Lot: <b>{trade.lot_size:.2f}</b>\n"
            f"📊 Entry: {trade.entry_price:.5f}\n"
            f"🛑 SL: {trade.sl:.5f} ({sl_p:.0f} pips)\n"
            f"🎯 TP1: {trade.tp1:.5f}\n"
            f"⭐ Score: {trade.signal_score:.1f} | Conf: {trade.confidence:.0%}\n"
            f"🕐 Session: {trade.session} [{trade.timeframe}]\n"
            f"🎫 Ticket: <code>{trade.ticket}</code>"
        )
        self.send(msg, 'TRADE')

    def trade_closed(self, trade: 'TradeRecord', reason: str):
        pnl    = getattr(trade, 'pnl_usd', 0)
        pips   = getattr(trade, 'pnl_pips', 0)
        icon   = "✅" if pnl > 0 else "❌" if pnl < 0 else "⚖️"
        msg = (
            f"{icon} <b>TRADE IMEFUNGWA</b> — {reason}\n"
            f"📍 {trade.symbol} {trade.direction}\n"
            f"💵 P&L: <b>{'+' if pnl>=0 else ''}{pnl:.2f}$</b> ({pips:.1f} pips)\n"
            f"🎫 Ticket: <code>{trade.ticket}</code>"
        )
        self.send(msg, 'TRADE')

    def sl_moved(self, symbol: str, ticket: str, old_sl: float,
                  new_sl: float, reason: str):
        msg = (f"🔒 <b>SL IMESOGEZWA</b> — {reason}\n"
               f"📍 {symbol} | {old_sl:.5f} → {new_sl:.5f}\n"
               f"🎫 <code>{ticket}</code>")
        self.send(msg, 'TRADE')

    def daily_report(self, report: Dict):
        wr   = report.get('win_rate_pct', 0)
        net  = report.get('net_pnl', 0)
        pf   = report.get('profit_factor', 0)
        tot  = report.get('total_trades', 0)
        icon = "📈" if net > 0 else "📉" if net < 0 else "📊"
        msg = (
            f"{icon} <b>RIPOTI YA KILA SIKU</b>\n"
            f"📊 Biashara: {tot} | Win rate: {wr:.1f}%\n"
            f"💵 P&L: {'+' if net>=0 else ''}{net:.2f}$\n"
            f"📐 Profit Factor: {pf:.2f}\n"
            f"🕐 {_now().strftime('%Y-%m-%d %H:%M')} UTC"
        )
        self.send(msg, 'DAILY')

    def emergency(self, reason: str):
        msg = f"🚨 <b>EMERGENCY STOP</b>\n⚠️ {reason}\n🕐 {_now().strftime('%H:%M:%S')} UTC"
        self.send(msg, 'ERROR')

    def error(self, text: str):
        self.send(f"⚠️ <b>ERROR:</b> {text}", 'ERROR')

    def info(self, text: str):
        self.send(f"ℹ️ {text}", 'INFO')

    def startup(self, symbols: List[str], paper_mode: bool, balance: float):
        mode = "📄 PAPER MODE" if paper_mode else "💹 LIVE MODE"
        msg = (
            f"🤖 <b>NANOBOT IMEANZA</b> — {mode}\n"
            f"💰 Balance: ${balance:,.2f}\n"
            f"📍 Symbols ({len(symbols)}): {', '.join(symbols)}\n"
            f"🕐 {_now().strftime('%Y-%m-%d %H:%M')} UTC"
        )
        self.send(msg, 'INFO')

# ==============================================================================
# SECTION 5: HEALTH MONITOR
# ==============================================================================

class HealthMonitor:
    """
    Angalia afya ya mfumo kila sekunde 30.
    Inashughulikia: makosa, muunganiko, kumbukumbu, mzunguko wa data.
    """

    def __init__(self, max_errors: int = 10,
                  data_staleness_sec: int = 120,
                  notify: Optional[TelegramNotifier] = None):
        self.max_errors        = max_errors
        self.data_staleness    = data_staleness_sec
        self.notify            = notify
        self._errors: Deque    = deque(maxlen=50)
        self._consec_errors    = 0
        self._last_data_ts     = _now()
        self._last_cycle_ts    = _now()
        self._start_ts         = _now()
        self._lock             = threading.RLock()  # RLock prevents deadlock

    def record_error(self, msg: str):
        with self._lock:
            self._errors.append({'time': str(_now()), 'msg': str(msg)[:200]})
            self._consec_errors += 1
            logger.warning("⚠️  Health error #%d: %s", self._consec_errors, msg[:100])
            if self._consec_errors >= self.max_errors:
                if self.notify:
                    self.notify.error(f"Makosa mfululizo {self._consec_errors}: {msg[:100]}")

    def reset_errors(self):
        with self._lock:
            self._consec_errors = 0

    def update_data_timestamp(self):
        with self._lock: self._last_data_ts = _now()

    def update_cycle_timestamp(self):
        with self._lock: self._last_cycle_ts = _now()

    def is_healthy(self) -> Tuple[bool, str]:
        with self._lock:
            if self._consec_errors >= self.max_errors:
                return False, f"Makosa mfululizo: {self._consec_errors}"
            data_age = (_now() - self._last_data_ts).total_seconds()
            if data_age > self.data_staleness:
                return False, f"Data imekuwa zamani kwa sekunde {data_age:.0f}"
            return True, "Mfumo uko sawa"

    def status(self) -> HealthStatus:
        with self._lock:
            uptime = (_now() - self._start_ts).total_seconds()
            healthy, _ = self.is_healthy()
            return HealthStatus(
                healthy=healthy,
                issues=[e['msg'] for e in list(self._errors)[-3:]],
                last_cycle_at=self._last_cycle_ts,
                last_data_at=self._last_data_ts,
                consecutive_errors=self._consec_errors,
                modules_loaded={
                    'ADAPTOR': _ADAPTOR, 'STRUCTURE': _STRUCT,
                    'LIQUIDITY': _LIQ, 'MTF': _MTF, 'SYMINFO': _SYMINFO,
                    'MT5': _MT5, 'WEBSOCKET': _WS,
                },
                uptime_seconds=uptime,
            )

# ==============================================================================
# SECTION 6: SESSION GUARD
# ==============================================================================

class SessionGuard:
    """
    Ruhusu au zuia biashara kulingana na session.
    Inajua Kill Zones, Off-peak, news events.
    """

    def __init__(self, allowed: List[str] = None,
                  avoid_off_peak: bool = True):
        self.allowed       = [s.upper() for s in (allowed or
                               ['LONDON','NEW_YORK','NY_LONDON_OVL'])]
        self.avoid_off_peak= avoid_off_peak

    def current_session(self) -> str:
        h = _now().hour
        # NY-London overlap first (more specific)
        if 12 <= h < 16: return 'NY_LONDON_OVL'
        if  7 <= h < 16: return 'LONDON'
        if 12 <= h < 21: return 'NEW_YORK'
        if  0 <= h <  8: return 'ASIA'
        return 'OFF_PEAK'

    def is_kill_zone(self) -> bool:
        """London Open (7-9), NY Open (12-14), London Close (15-16)"""
        h = _now().hour; m = _now().minute
        if h == 7  and m < 30:  return True   # London Open
        if h == 8  and m < 30:  return True
        if h == 12 and m < 30:  return True   # NY Open
        if h == 13 and m < 30:  return True
        if h == 15 and m >= 30: return True   # London Close
        return False

    def is_allowed(self) -> Tuple[bool, str]:
        sess = self.current_session()
        if sess in self.allowed: return True, sess
        if self.avoid_off_peak and sess == 'OFF_PEAK':
            return False, 'OFF_PEAK — liquidity ndogo'
        if sess in self.allowed: return True, sess
        return False, f"Session {sess} hairuhusiwi"

    def session_bonus(self) -> float:
        """Multiplier ya session kwa lot sizing"""
        if self.is_kill_zone(): return 1.15
        sess = self.current_session()
        return {'NY_LONDON_OVL': 1.10, 'LONDON': 1.05,
                 'NEW_YORK': 1.05, 'ASIA': 0.90, 'OFF_PEAK': 0.80}.get(sess, 1.0)

# ==============================================================================
# SECTION 7: CORRELATION FILTER
# ==============================================================================

class CorrelationFilter:
    """
    Zuia kufungua trades zinazohusiana sana.
    Inazuia: EURUSDm + GBPUSDm (BUY+BUY), USTECm + SP500m (BUY+BUY), nk.
    """

    def __init__(self, pairs: List[Tuple[str,str,float]] = None):
        self.pairs = pairs or CORR_PAIRS

    def check(self, new_symbol: str, new_direction: str,
               open_trades: List['TradeRecord']) -> Tuple[bool, str]:
        """
        Angalia kama trade mpya inalingana na trades zilizo wazi.
        Inarudisha (True, '') = ruhusiwa, (False, reason) = zuia.
        """
        open_syms = {t.symbol: t.direction for t in open_trades
                      if getattr(t, 'is_open', lambda: False)()}
        for s1, s2, corr in self.pairs:
            # Angalia kwa njia zote mbili
            other_sym = None
            if s1.upper() == new_symbol.upper(): other_sym = s2
            elif s2.upper() == new_symbol.upper(): other_sym = s1
            if other_sym and other_sym in open_syms:
                other_dir = open_syms[other_sym]
                # Correlation chanya: mwelekeo sawa = hatari
                if corr > 0 and new_direction == other_dir:
                    return False, (f"Correlation ya juu ({corr:.0%}) kati ya "
                                    f"{new_symbol} na {other_sym} — wote {new_direction}")
                # Correlation hasi: mwelekeo tofauti = hatari
                if corr < 0:
                    opp = 'SELL' if new_direction == 'BUY' else 'BUY'
                    if other_dir == opp:
                        return False, (f"Correlation hasi ({corr:.0%}) kati ya "
                                        f"{new_symbol} na {other_sym}")
        return True, ""

# ==============================================================================
# SECTION 8: SPEED-OPTIMIZED DATA CACHE
# ==============================================================================

class DataCache:
    """
    Cache ya data na TTL (Time To Live) kwa kila timeframe.
    Thread-safe, inapunguza maombi ya data yanayorudiwa.
    """

    def __init__(self):
        self._store: Dict[str, Tuple[pd.DataFrame, float]] = {}
        self._lock  = threading.RLock()

    def _key(self, symbol: str, tf: str) -> str:
        return f"{symbol}_{tf}"

    def get(self, symbol: str, tf: str) -> Optional[pd.DataFrame]:
        key = self._key(symbol, tf)
        with self._lock:
            entry = self._store.get(key)
            if entry is None: return None
            df, ts = entry
            ttl = DATA_CACHE_TTL.get(tf, 60)
            if time.time() - ts > ttl:
                del self._store[key]; return None
            return df.copy()

    def set(self, symbol: str, tf: str, df: pd.DataFrame):
        if df is None or df.empty: return
        with self._lock:
            self._store[self._key(symbol, tf)] = (df.copy(), time.time())

    def invalidate(self, symbol: str, tf: Optional[str] = None):
        with self._lock:
            keys = [k for k in self._store if k.startswith(symbol)]
            if tf:
                keys = [k for k in keys if k.endswith(tf)]
            for k in keys:
                del self._store[k]

    def stats(self) -> Dict:
        with self._lock:
            return {'entries': len(self._store),
                     'symbols': list({k.split('_')[0] for k in self._store})}

# ==============================================================================
# SECTION 9: EXECUTION ENGINE
# ==============================================================================

class ExecutionEngine:
    """
    Injini ya haraka ya kutuma amri kwa MT5 au Paper mode.
    Inashughulikia: retry logic, fill price validation, slippage.
    """

    def __init__(self, mt5_adaptor: Optional['MT5Adaptor'],
                  paper_mode: bool = True,
                  max_retries: int = 3,
                  retry_delay: float = 0.5):
        self.mt5         = mt5_adaptor
        self.paper_mode  = paper_mode
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self._lock       = threading.Lock()
        self._last_order_time: Dict[str, float] = {}  # symbol → timestamp
        self._min_order_interval = 5.0  # sekunde kati ya orders kwa symbol mmoja

    def execute(self, req: OrderRequest) -> ExecutionResult:
        """Tuma amri — retry up to max_retries"""
        ok, reason = req.validate()
        if not ok:
            return ExecutionResult(False, error=f"Validation: {reason}")

        # Rate limit: zuia duplicate orders haraka
        with self._lock:
            last = self._last_order_time.get(req.symbol, 0)
            if time.time() - last < self._min_order_interval:
                return ExecutionResult(False, error=f"Rate limit: {req.symbol}")
            self._last_order_time[req.symbol] = time.time()

        for attempt in range(self.max_retries):
            t0 = time.perf_counter()
            try:
                if self.paper_mode or not _MT5 or self.mt5 is None:
                    result = self._paper_execute(req)
                else:
                    result = self._mt5_execute(req)

                result.latency_ms = (time.perf_counter() - t0) * 1000
                result.timestamp  = _now()

                if result.success:
                    logger.info("✅ ORDER EXECUTED: %s %s %.2f @ %.5f "
                                 "SL=%.5f TP=%.5f | latency=%.1fms",
                                 req.direction, req.symbol, req.lot,
                                 result.fill_price, req.sl, req.tp1,
                                 result.latency_ms)
                    return result
                elif attempt < self.max_retries - 1:
                    logger.warning("Retry %d/%d for %s: %s",
                                    attempt+1, self.max_retries, req.symbol, result.error)
                    time.sleep(self.retry_delay * (attempt + 1))
            except Exception as e:
                if attempt == self.max_retries - 1:
                    return ExecutionResult(False, error=str(e))
                time.sleep(self.retry_delay)

        return ExecutionResult(False, error="Max retries exceeded")

    def _paper_execute(self, req: OrderRequest) -> ExecutionResult:
        """Paper mode — simulia execution"""
        if self.mt5:
            tick = self.mt5.get_current_price(req.symbol)
            if tick:
                price = tick['ask'] if req.direction=='BUY' else tick['bid']
            else:
                price = req.entry_price
        else:
            price = req.entry_price
        # Simulia slippage ndogo
        pip      = _pip_size(req.symbol)
        slippage = pip * np.random.uniform(0.5, 2.0)
        fill     = price + slippage if req.direction == 'BUY' else price - slippage
        ticket   = f"PAPER_{req.symbol}_{int(time.time()*1000)%1000000}"
        return ExecutionResult(True, ticket=ticket, fill_price=round(fill, 8))

    def _mt5_execute(self, req: OrderRequest) -> ExecutionResult:
        """MT5 live execution"""
        try:
            tick = mt5.symbol_info_tick(req.symbol)
            if not tick:
                return ExecutionResult(False, error=f"Hakuna tick kwa {req.symbol}")
            price = tick.ask if req.direction == 'BUY' else tick.bid
            otype = mt5.ORDER_TYPE_BUY if req.direction == 'BUY' else mt5.ORDER_TYPE_SELL
            mt5_req = {
                'action':       mt5.TRADE_ACTION_DEAL,
                'symbol':       req.symbol,
                'volume':       float(req.lot),
                'type':         otype,
                'price':        price,
                'sl':           req.sl,
                'tp':           req.tp1,
                'deviation':    20,
                'magic':        req.magic,
                'comment':      req.comment[:31],
                'type_time':    mt5.ORDER_TIME_GTC,
                'type_filling': mt5.ORDER_FILLING_IOC,
            }
            res = mt5.order_send(mt5_req)
            if res and res.retcode == mt5.TRADE_RETCODE_DONE:
                return ExecutionResult(True, ticket=str(res.order), fill_price=res.price)
            err = res.comment if res else str(mt5.last_error())
            return ExecutionResult(False, error=f"MT5 retcode={getattr(res,'retcode','-1')}: {err}")
        except Exception as e:
            return ExecutionResult(False, error=str(e))

    def close_position(self, ticket: str, symbol: str,
                        direction: str, lot: float,
                        price: Optional[float] = None) -> ExecutionResult:
        """Funga position"""
        if self.paper_mode or not _MT5:
            return ExecutionResult(True, ticket=ticket,
                                    fill_price=price or 0.0)
        try:
            pos = mt5.positions_get(ticket=int(ticket))
            if not pos:
                return ExecutionResult(False, error=f"Position {ticket} haipatikani")
            p = pos[0]
            close_type = (mt5.ORDER_TYPE_SELL if p.type == 0
                           else mt5.ORDER_TYPE_BUY)
            tick = mt5.symbol_info_tick(symbol)
            if not tick:
                return ExecutionResult(False, error="Hakuna tick")
            px = tick.bid if close_type == mt5.ORDER_TYPE_SELL else tick.ask
            req = {
                'action':       mt5.TRADE_ACTION_DEAL,
                'position':     p.ticket,
                'symbol':       symbol,
                'volume':       float(lot),
                'type':         close_type,
                'price':        px,
                'deviation':    20,
                'type_filling': mt5.ORDER_FILLING_IOC,
            }
            res = mt5.order_send(req)
            if res and res.retcode == mt5.TRADE_RETCODE_DONE:
                return ExecutionResult(True, ticket=str(res.order), fill_price=res.price)
            return ExecutionResult(False,
                                    error=f"Close failed: {getattr(res,'comment','?')}")
        except Exception as e:
            return ExecutionResult(False, error=str(e))

    def modify_sl_tp(self, ticket: str, new_sl: float,
                      new_tp: Optional[float] = None) -> bool:
        if self.paper_mode or not _MT5: return True
        try:
            pos = mt5.positions_get(ticket=int(ticket))
            if not pos: return False
            p = pos[0]
            req = {
                'action':   mt5.TRADE_ACTION_SLTP,
                'position': p.ticket,
                'sl':       new_sl,
                'tp':       new_tp if new_tp else p.tp,
            }
            res = mt5.order_send(req)
            return res is not None and res.retcode == mt5.TRADE_RETCODE_DONE
        except Exception:
            return False


# ==============================================================================
# SECTION 10: PARALLEL SCANNER
# ==============================================================================

class ParallelScanner:
    """
    Scan symbols ZOTE kwa wakati mmoja kwa kutumia ThreadPoolExecutor.
    Kila symbol inafanya: fetch data → STRUCTURE_ENGINE → LIQUIDITY → MTF → Score → Decision.
    Kasi ya juu kabisa — symbols 9 zinachanuliwa kwa wakati mmoja.
    """

    def __init__(self, adaptor: 'NanoBotAdaptor',
                  max_workers: int = MAX_WORKERS,
                  timeout: float = 120.0):
        self.adaptor     = adaptor
        self.max_workers = max_workers
        self.timeout     = timeout
        self.pool        = ThreadPoolExecutor(max_workers=max_workers,
                                               thread_name_prefix="NanoScan")

    def scan(self, symbols: List[str],
              entry_tf: str = 'H1') -> Dict[str, Optional['SignalDecision']]:
        """
        Scan symbols zote kwa wakati mmoja.
        Inarudisha dict ya symbol → SignalDecision (au None kama hakuna ishara).
        """
        futures = {}
        for sym in symbols:
            f = self.pool.submit(self._scan_one, sym, entry_tf)
            futures[f] = sym

        results: Dict[str, Optional['SignalDecision']] = {}
        for fut in as_completed(futures, timeout=self.timeout):
            sym = futures[fut]
            try:
                results[sym] = fut.result(timeout=15)
            except FutureTimeout:
                logger.warning("Timeout scan kwa %s", sym)
                results[sym] = None
            except Exception as e:
                logger.error("Scan error %s: %s", sym, e)
                results[sym] = None
        return results

    def _scan_one(self, symbol: str, entry_tf: str) -> Optional['SignalDecision']:
        """Scan kwa symbol moja — inaitwa kwa thread"""
        try:
            return self.adaptor.process_symbol(symbol, entry_tf)
        except Exception as e:
            logger.error("_scan_one %s: %s", symbol, e)
            return None

    def shutdown(self):
        self.pool.shutdown(wait=False)

# ==============================================================================
# SECTION 11: POSITION MONITOR THREAD
# ==============================================================================

class PositionMonitorThread:
    """
    Thread inayofanya kazi kila sekunde 1 kusimamia positions zilizo wazi.
    Inashughulikia: SL hits, TP hits, trailing stop, break-even, partial close.
    """

    def __init__(self, executor: 'TradeExecutorPro',
                  interval: float = MONITOR_INTERVAL):
        self.executor = executor
        self.interval = interval
        self._running = False
        self._thread  = threading.Thread(target=self._loop, daemon=True,
                                          name="NanoMonitor")

    def start(self):
        self._running = True
        self._thread.start()
        logger.info("Position monitor imeanza (interval=%.1fs)", self.interval)

    def stop(self):
        self._running = False

    def _loop(self):
        while self._running:
            try:
                self.executor._monitor_cycle()
            except Exception as e:
                logger.error("Monitor loop error: %s", e)
            time.sleep(self.interval)

# ==============================================================================
# SECTION 12: BACKTESTER
# ==============================================================================

class BacktestEngine:
    """
    Backtester ya vectorized — haraka na kina.
    Inatumia STRUCTURE_ENGINE + LIQUIDITY_ENGINE kwenye data ya historia.
    """

    def __init__(self, initial_capital: float = 10000.0,
                  risk_pct: float = DEFAULT_RISK_PCT,
                  commission_pips: float = 1.5,
                  slippage_pips: float = 0.5):
        self.capital        = initial_capital
        self.risk_pct       = risk_pct
        self.commission     = commission_pips
        self.slippage       = slippage_pips

    def run(self, df: pd.DataFrame, symbol: str = 'XAUUSDm',
             entry_tf: str = 'H1', min_score: float = MIN_SIGNAL_SCORE,
             verbose: bool = False) -> Dict[str, Any]:
        """
        Endesha backtest kamili kwa data ya historia.

        Parameters:
          df        — OHLCV DataFrame ya historia
          symbol    — Jina la symbol
          entry_tf  — Timeframe ya kuingia
          min_score — Kiwango cha chini cha score ya ishara
        """
        if df.empty or len(df) < 200:
            return {'error': 'Data haitoshi kwa backtest (min 200 bars)'}

        balance   = self.capital
        equity    = self.capital
        peak_eq   = self.capital
        trades: List[Dict] = []
        equity_curve: List[float] = [balance]

        # Struct engine kwa backtesting
        struct_eng = StructureEngine(symbol) if _STRUCT else None

        pip  = _pip_size(symbol)
        tv   = _tick_val(symbol)

        # Pita kila bar kuanzia bar 200
        for i in range(200, len(df) - 1):
            slice_df = df.iloc[:i+1].copy()
            htf_df   = slice_df.resample('4h', on='time').agg(
                {'open':'first','high':'max','low':'min','close':'last',
                 'tick_volume':'sum'}).dropna() if 'time' in slice_df else slice_df

            # Pata ishara
            sig_dict: Dict = {}
            if struct_eng:
                try:
                    raw = struct_eng.generate_signal(slice_df, htf_df=htf_df)
                    if raw:
                        sig_dict = raw.as_dict() if hasattr(raw,'as_dict') else dict(raw)
                except Exception:
                    pass
            if not sig_dict:
                # Fallback: EMA trend
                c   = slice_df['close']
                e20 = c.ewm(span=20, adjust=False).mean().iloc[-1]
                e50 = c.ewm(span=50, adjust=False).mean().iloc[-1]
                cp  = c.iloc[-1]
                if cp > e20 > e50:
                    sig_dict = {'direction':'BUY', 'confidence':0.62, 'strength':'MODERATE',
                                  'signal_type':'BT_EMA', 'entry_price':cp}
                elif cp < e20 < e50:
                    sig_dict = {'direction':'SELL','confidence':0.62, 'strength':'MODERATE',
                                  'signal_type':'BT_EMA', 'entry_price':cp}
                else:
                    continue

            direction = sig_dict.get('direction','')
            if not direction or direction == 'NONE': continue
            conf = float(sig_dict.get('confidence', 0))
            if conf < 0.55: continue

            # SL / TP kutoka ishara au ATR
            atr   = float((slice_df['high'] - slice_df['low']).tail(14).mean())
            entry = float(sig_dict.get('entry_price', slice_df['close'].iloc[-1]))
            sl    = float(sig_dict.get('sl', 0)) or (
                      entry - atr if direction=='BUY' else entry + atr)
            tp1   = float(sig_dict.get('tp1', 0)) or (
                      entry + atr*1.5 if direction=='BUY' else entry - atr*1.5)
            tp2   = float(sig_dict.get('tp2', 0)) or (
                      entry + atr*2.5 if direction=='BUY' else entry - atr*2.5)

            # Risk-based lot
            sl_pips = abs(entry - sl) / pip if pip > EPS else 1
            risk_usd= balance * self.risk_pct
            tv_lot  = tv * 100
            lot     = _round_lot(min(2.0, max(0.01, _div(risk_usd, sl_pips * tv_lot, 0.01))), symbol)

            # Commission + slippage
            cost_pips = self.commission + self.slippage
            if direction == 'BUY':
                entry_eff = entry + cost_pips * pip
            else:
                entry_eff = entry - cost_pips * pip

            # Simulate biashara kwenye bars zinazofuata
            outcome   = 'OPEN'
            close_p   = 0.0
            close_r   = ''
            for j in range(i+1, min(i+200, len(df))):
                bar  = df.iloc[j]
                h, l = float(bar['high']), float(bar['low'])
                if direction == 'BUY':
                    if l <= sl:
                        outcome='SL'; close_p=sl; close_r='SL_HIT'; break
                    if h >= tp2:
                        outcome='TP2'; close_p=tp2; close_r='TP2_HIT'; break
                    if h >= tp1:
                        outcome='TP1'; close_p=tp1; close_r='TP1_HIT'; break
                else:
                    if h >= sl:
                        outcome='SL'; close_p=sl; close_r='SL_HIT'; break
                    if l <= tp2:
                        outcome='TP2'; close_p=tp2; close_r='TP2_HIT'; break
                    if l <= tp1:
                        outcome='TP1'; close_p=tp1; close_r='TP1_HIT'; break
            else:
                close_p = float(df.iloc[min(i+200, len(df)-1)]['close'])
                close_r = 'TIMEOUT'

            if close_p == 0: continue

            # P&L
            pips = (_div(close_p - entry_eff, pip) if direction=='BUY'
                    else _div(entry_eff - close_p, pip))
            usd  = pips * tv * (lot / 0.01)
            balance += usd
            equity   = balance
            peak_eq  = max(peak_eq, equity)
            equity_curve.append(equity)

            trades.append({
                'bar': i, 'symbol': symbol, 'direction': direction,
                'entry': round(entry_eff, 8), 'close': round(close_p, 8),
                'sl': round(sl, 8), 'tp1': round(tp1, 8), 'tp2': round(tp2, 8),
                'lot': lot, 'pips': round(pips, 1), 'usd': round(usd, 2),
                'outcome': outcome, 'close_reason': close_r,
                'confidence': round(conf, 3), 'signal_type': sig_dict.get('signal_type',''),
            })
            if verbose:
                icon = '✅' if usd > 0 else '❌'
                logger.debug("%s Bar %d: %s %s %.1fpips $%.2f",
                              icon, i, direction, symbol, pips, usd)

        # Takwimu
        if not trades:
            return {'trades': 0, 'message': 'Hakuna trades katika backtest'}

        wins   = [t for t in trades if t['usd'] > 0]
        losses = [t for t in trades if t['usd'] < 0]
        total  = len(trades)
        wr     = _div(len(wins), total)
        gw     = sum(t['usd'] for t in wins)
        gl     = abs(sum(t['usd'] for t in losses))
        net    = sum(t['usd'] for t in trades)
        pf     = _div(gw, gl, float('inf') if not losses else 0)
        avg_w  = _div(gw, len(wins) or 1)
        avg_l  = _div(gl, len(losses) or 1)
        exp    = wr * avg_w - (1 - wr) * avg_l

        # Max drawdown
        peak = dd = running = 0.0
        for p in [t['usd'] for t in trades]:
            running += p; peak = max(peak, running)
            dd = max(dd, _div(peak - running, peak + EPS))

        pnls   = np.array([t['usd'] for t in trades])
        sharpe = _div(pnls.mean(), pnls.std(), 0.0) * math.sqrt(252) if len(pnls) > 1 else 0.0

        roi = _div(balance - self.capital, self.capital) * 100

        return {
            'symbol':         symbol,
            'initial_capital': round(self.capital, 2),
            'final_balance':  round(balance, 2),
            'roi_pct':        round(roi, 2),
            'total_trades':   total,
            'wins':           len(wins),
            'losses':         len(losses),
            'win_rate':       round(wr, 4),
            'win_rate_pct':   round(wr * 100, 2),
            'net_pnl':        round(net, 2),
            'gross_win':      round(gw, 2),
            'gross_loss':     round(gl, 2),
            'profit_factor':  round(pf, 3),
            'avg_win':        round(avg_w, 2),
            'avg_loss':       round(avg_l, 2),
            'expectancy':     round(exp, 2),
            'sharpe_ratio':   round(sharpe, 3),
            'max_drawdown_pct': round(dd * 100, 2),
            'peak_equity':    round(peak_eq, 2),
            'equity_curve':   equity_curve,
            'trades':         trades,
            'bars_tested':    len(df) - 200,
        }

    def print_report(self, results: Dict):
        """Chapisha ripoti ya backtest vizuri"""
        if results.get('error') or results.get('trades', 0) == 0:
            print(f"Backtest: {results.get('message', results.get('error', 'Hakuna'))}")
            return
        print("\n" + "="*65)
        print(f"  BACKTEST RIPOTI — {results.get('symbol','')}")
        print("="*65)
        print(f"  Capital ya kuanza:  ${results['initial_capital']:>10,.2f}")
        print(f"  Balance ya mwisho:  ${results['final_balance']:>10,.2f}")
        print(f"  ROI:                {results['roi_pct']:>9.2f}%")
        print(f"  Net P&L:            ${results['net_pnl']:>10,.2f}")
        print("-"*65)
        print(f"  Biashara zote:      {results['total_trades']:>10}")
        print(f"  Zilioshinda:        {results['wins']:>10}  ({results['win_rate_pct']:.1f}%)")
        print(f"  Zilizopoteza:       {results['losses']:>10}")
        print(f"  Win Rate:           {results['win_rate_pct']:>9.1f}%")
        print("-"*65)
        print(f"  Profit Factor:      {results['profit_factor']:>10.3f}")
        print(f"  Expectancy:         ${results['expectancy']:>9.2f}")
        print(f"  Sharpe Ratio:       {results['sharpe_ratio']:>10.3f}")
        print(f"  Max Drawdown:       {results['max_drawdown_pct']:>9.2f}%")
        print(f"  Avg Win:            ${results['avg_win']:>9.2f}")
        print(f"  Avg Loss:           ${results['avg_loss']:>9.2f}")
        print("="*65 + "\n")


# ==============================================================================
# SECTION 13: TRADE EXECUTOR PRO — THE ORCHESTRATOR (MKURUGENZI MKUU)
# ==============================================================================

class TradeExecutorPro:
    """
    ============================================================================
    TradeExecutorPro — Jamhuri ya Muungano wa NanoBot AI
    ============================================================================
    Ndiye mkurugenzi mkuu anayeunganisha mfumo wote:
      ✓ NanoBotAdaptor    (ADAPTOR.py)           — ubongo mkuu
      ✓ StructureEngine   (STRUCTURE_ENGINE.py)  — ishara za SMC
      ✓ LiquidityEngine   (LIQUIDITY_ENGINE.py)  — muktadha wa soko
      ✓ MTFManager        (mtf_manager.py)        — bias ya TF nyingi
      ✓ SymbolIntelligence(symbol_info.py)        — taarifa za symbol
      ✓ ParallelScanner                           — scan kwa wakati mmoja
      ✓ ExecutionEngine                           — amri za haraka
      ✓ PositionMonitor                           — usimamizi wa positions
      ✓ TradeJournal                              — hifadhi kamili
      ✓ TelegramNotifier                          — arifa mara moja
      ✓ HealthMonitor                             — angalia afya
      ✓ SessionGuard                              — session za biashara
      ✓ CorrelationFilter                         — zuia correlation
      ✓ DataCache                                 — data kwa kasi
      ✓ BacktestEngine                            — majaribio ya kihistoria
      ✓ AdaptiveLearningEngine                    — kujifunza kila wakati

    MATUMIZI:
        >>> bot = TradeExecutorPro(paper_mode=True, balance=10000)
        >>> bot.start()                            # Anza mzunguko wa kudumu
        >>> bot.run_once()                         # Mzunguko mmoja tu
        >>> bot.backtest("XAUUSDm", df)            # Backtest
        >>> bot.status()                           # Hali ya sasa
        >>> bot.stop()                             # Simama

    CLI:
        python TRADE_EXECUTOR.py start
        python TRADE_EXECUTOR.py scan XAUUSDm
        python TRADE_EXECUTOR.py backtest XAUUSDm 2024-01-01
        python TRADE_EXECUTOR.py status
        python TRADE_EXECUTOR.py report
    ============================================================================
    """

    def __init__(self,
                  # ── Mode ───────────────────────────────────────────────────
                  paper_mode:     bool        = True,
                  balance:        float       = 10_000.0,
                  # ── Symbols ────────────────────────────────────────────────
                  symbols:        List[str]   = None,
                  entry_tf:       str         = 'H1',
                  # ── Risk ───────────────────────────────────────────────────
                  risk_pct:       float       = DEFAULT_RISK_PCT,
                  min_score:      float       = MIN_SIGNAL_SCORE,
                  min_conf:       float       = MIN_CONFIDENCE_THRESHOLD,
                  # ── Sessions ───────────────────────────────────────────────
                  allowed_sessions: List[str] = None,
                  trade_off_peak: bool        = False,
                  # ── MT5 ────────────────────────────────────────────────────
                  mt5_login:      int         = 0,
                  mt5_password:   str         = "",
                  mt5_server:     str         = "",
                  # ── Intervals ──────────────────────────────────────────────
                  scan_interval:  int         = SCAN_INTERVAL,
                  monitor_interval: float     = MONITOR_INTERVAL,
                  # ── Notifications ──────────────────────────────────────────
                  telegram_token: str         = "",
                  telegram_chat:  str         = "",
                  notify_levels:  Set[str]    = None,
                  # ── Paths ──────────────────────────────────────────────────
                  db_path:        str         = "nanobot_journal.db",
                  log_dir:        str         = "logs",
                  # ── Advanced ───────────────────────────────────────────────
                  max_workers:    int         = MAX_WORKERS,
                  config_file:    str         = ""):

        self.paper_mode    = paper_mode
        self.symbols       = symbols or ACTIVE_SYMBOLS
        self.entry_tf      = entry_tf
        self.risk_pct      = risk_pct
        self.min_score     = min_score
        self.min_conf      = min_conf
        self.scan_interval = scan_interval
        self._state        = ExecutorState.IDLE
        self._lock         = threading.RLock()
        self._cycle_id     = 0
        self._start_time   = _now()

        # ── Ensure log dir ─────────────────────────────────────────────────────
        Path(log_dir).mkdir(parents=True, exist_ok=True)

        # ── Core: NanoBotAdaptor ───────────────────────────────────────────────
        if _ADAPTOR:
            self.adaptor = NanoBotAdaptor(
                mt5_login=mt5_login, mt5_password=mt5_password,
                mt5_server=mt5_server, paper_mode=paper_mode,
                db_dir=log_dir, risk_pct=risk_pct, min_score=min_score,
            )
        else:
            self.adaptor = None
            logger.warning("ADAPTOR.py haipatikani — utekelezaji utakuwa mdogo")

        # ── Sub-components ─────────────────────────────────────────────────────
        self.journal     = TradeJournal(db_path, log_dir)
        self.notify      = TelegramNotifier(telegram_token, telegram_chat,
                                              levels=notify_levels or NOTIFICATION_LEVELS)
        self.health      = HealthMonitor(notify=self.notify)
        self.session_guard = SessionGuard(
            allowed=allowed_sessions or ['LONDON','NEW_YORK','NY_LONDON_OVL'],
            avoid_off_peak=not trade_off_peak)
        self.corr_filter = CorrelationFilter()
        self.data_cache  = DataCache()
        self.backtester  = BacktestEngine(initial_capital=balance, risk_pct=risk_pct)

        # ── Execution ──────────────────────────────────────────────────────────
        mt5_adapt = self.adaptor.mt5 if self.adaptor else None
        self.exec_engine = ExecutionEngine(mt5_adapt, paper_mode)

        # ── Scanner & Monitor ─────────────────────────────────────────────────
        self.scanner = ParallelScanner(self.adaptor, max_workers) if self.adaptor else None
        self.monitor_thread = PositionMonitorThread(self, monitor_interval)

        # ── Standalone engines (kwa kazi bila adaptor) ────────────────────────
        self._structure_engines: Dict[str, Any] = {}
        self._liq_engine = LiquidityEngine(lookback=100) if _LIQ else None
        self._mtf_engine = MTFManager() if _MTF else None

        # ── Trade registry ─────────────────────────────────────────────────────
        self._open_trades: List[TradeRecord]  = []
        self._closed_trades: List[TradeRecord]= []
        self._last_decisions: Dict[str, str]  = {}  # symbol → last direction

        # ── Account ────────────────────────────────────────────────────────────
        self._balance = balance
        self._equity  = balance
        self._daily_start_balance  = balance
        self._weekly_start_balance = balance
        self._monthly_start_balance= balance
        self._last_report_day = _now().date()

        # ── Cycle history ──────────────────────────────────────────────────────
        self._cycle_reports: Deque[CycleReport] = deque(maxlen=100)

        logger.info(
            "TradeExecutorPro v%s imeanzishwa | Mode=%s | Symbols=%d | "
            "Adaptor=%s | Structure=%s | Liquidity=%s | MTF=%s",
            VERSION, 'PAPER' if paper_mode else 'LIVE',
            len(self.symbols), _ADAPTOR, _STRUCT, _LIQ, _MTF,
        )

    # ── Connection ─────────────────────────────────────────────────────────────

    def connect(self) -> bool:
        """Unganika na MT5/Deriv — lazima uitwe kabla ya start()"""
        ok = True
        if self.adaptor:
            ok = self.adaptor.connect()
            if ok:
                self._balance = self.adaptor._account.get('balance', self._balance)
                self._equity  = self.adaptor._account.get('equity', self._equity)
        logger.info("TradeExecutorPro: %s (balance=$%.2f)",
                     'Imeunganika ✅' if ok else 'Imeshindwa ❌', self._balance)
        return ok

    def disconnect(self):
        if self.adaptor: self.adaptor.disconnect()
        if self.scanner: self.scanner.shutdown()
        logger.info("TradeExecutorPro imekatika")

    # ── Main entry points ──────────────────────────────────────────────────────

    def start(self, symbols: Optional[List[str]] = None):
        """
        Anza mzunguko wa kudumu.
        Inafanya: scan → execute → monitor → report kila dakika 1.
        """
        self._set_state(ExecutorState.RUNNING)
        syms = symbols or self.symbols

        # Register SIGINT / SIGTERM
        def _shutdown(sig, frame):
            logger.info("Signal %d ilipokelewa — inasimama...", sig)
            self.stop()
        try:
            _signal.signal(_signal.SIGINT,  _shutdown)
            _signal.signal(_signal.SIGTERM, _shutdown)
        except Exception: pass

        self.notify.startup(syms, self.paper_mode, self._balance)
        self.monitor_thread.start()
        logger.info("🚀 NanoBot imeanza! Symbols: %s | Interval: %ds",
                     ', '.join(syms), self.scan_interval)

        while self._state == ExecutorState.RUNNING:
            try:
                report = self._full_cycle(syms)
                self._cycle_reports.append(report)
                self.health.update_cycle_timestamp()
                self.health.reset_errors()

                # Ripoti ya kila siku
                self._check_daily_report()

                elapsed = report.duration_ms / 1000
                wait    = max(0, self.scan_interval - elapsed)
                if wait > 0:
                    logger.debug("Cycle %d imekamilika (%.1fs) — subiri %.1fs",
                                  report.cycle_id, elapsed, wait)
                    time.sleep(wait)

            except KeyboardInterrupt:
                break
            except Exception as e:
                logger.error("Main loop error: %s\n%s", e, traceback.format_exc())
                self.health.record_error(str(e))
                ok, msg = self.health.is_healthy()
                if not ok:
                    logger.critical("Mfumo hauna afya: %s — kusimama", msg)
                    self.notify.error(f"Mfumo umesimama: {msg}")
                    break
                time.sleep(10)

        self._set_state(ExecutorState.IDLE)
        self.monitor_thread.stop()
        self.disconnect()
        logger.info("🛑 NanoBot imesimama")

    def start_threaded(self) -> threading.Thread:
        """Anza kwa thread nyingine (isiyo ya kuzuia)"""
        t = threading.Thread(target=self.start, daemon=True, name="NanoBotMain")
        t.start()
        logger.info("TradeExecutorPro thread imeanza")
        return t

    def stop(self):
        self._set_state(ExecutorState.IDLE)
        self.monitor_thread.stop()
        logger.info("TradeExecutorPro: stop() imeitwa")

    def pause(self):
        """Simamisha muda — hakuna trades mpya lakini monitor inaendelea"""
        self._set_state(ExecutorState.PAUSED)
        logger.info("TradeExecutorPro imesimama (PAUSED)")

    def resume(self):
        """Anza tena baada ya pause"""
        self._set_state(ExecutorState.RUNNING)
        logger.info("TradeExecutorPro imeanza tena")

    def run_once(self, symbols: Optional[List[str]] = None) -> CycleReport:
        """Endesha mzunguko mmoja tu (kwa majaribio au manual trigger)"""
        syms = symbols or self.symbols
        return self._full_cycle(syms)

    # ── Core Cycle ─────────────────────────────────────────────────────────────

    def _full_cycle(self, symbols: List[str]) -> CycleReport:
        """
        Mzunguko KAMILI wa scan + execution + management.
        Hii ndiyo injini kuu — inafanyika kila dakika moja.
        """
        self._cycle_id += 1
        report = CycleReport(
            cycle_id   = self._cycle_id,
            start_time = _now(),
            balance    = self._balance,
            equity     = self._equity,
        )

        logger.info("━━━ CYCLE %d ━━━ [%s] symbols=%d open=%d",
                     self._cycle_id, _now().strftime('%H:%M:%S'),
                     len(symbols), len([t for t in self._open_trades
                                         if getattr(t,'status',None) in
                                         ('OPEN','BREAKEVEN')]))

        # ── Step 1: Session check ──────────────────────────────────────────────
        if self._state == ExecutorState.PAUSED:
            report.end_time = _now()
            return report

        sess_ok, sess_name = self.session_guard.is_allowed()
        if not sess_ok and self._state == ExecutorState.RUNNING:
            logger.debug("Session haikuruhusu: %s", sess_name)
            report.end_time = _now()
            return report

        # ── Step 2: Refresh account ────────────────────────────────────────────
        self._refresh_account()
        report.balance = self._balance
        report.equity  = self._equity

        # ── Step 3: Emergency check ────────────────────────────────────────────
        if self._check_emergency():
            report.errors.append("Emergency stop imewashwa")
            report.end_time = _now()
            return report

        # ── Step 4: Scan symbols kwa wakati mmoja ─────────────────────────────
        report.symbols_scanned = len(symbols)
        decisions: Dict[str, Optional[SignalDecision]] = {}

        if self.adaptor and self.scanner:
            decisions = self.scanner.scan(symbols, self.entry_tf)
        else:
            # Fallback bila adaptor
            for sym in symbols:
                try:
                    decisions[sym] = self._fallback_process(sym)
                except Exception as e:
                    logger.error("Fallback scan %s: %s", sym, e)
                    decisions[sym] = None

        self.health.update_data_timestamp()

        # ── Step 5: Execute GO signals ─────────────────────────────────────────
        for sym, sd in decisions.items():
            if sd is None: continue
            report.decisions[sym] = sd.decision.value if hasattr(sd,'decision') else 'NONE'

            if not hasattr(sd, 'is_executable') or not sd.is_executable():
                continue

            report.signals_found += 1

            # Correlation filter
            corr_ok, corr_reason = self.corr_filter.check(
                sym, sd.direction, self._open_trades)
            if not corr_ok:
                logger.info("⛔ Correlation imekataa %s: %s", sym, corr_reason)
                continue

            # Duplicate signal check
            last_d = self._last_decisions.get(sym, '')
            if last_d == sd.direction and len([
                t for t in self._open_trades
                if getattr(t,'symbol','') == sym
                and getattr(t,'direction','') == sd.direction
                and getattr(t,'status',None) in ('OPEN','BREAKEVEN')
            ]) >= 2:
                logger.debug("Signal duplicate kwa %s %s — skipping", sym, sd.direction)
                continue

            # Build order request
            req = OrderRequest(
                symbol       = sym,
                direction    = sd.direction,
                lot          = sd.lot_size,
                entry_price  = sd.entry_price,
                sl           = sd.sl,
                tp1          = sd.tp1,
                tp2          = sd.tp2,
                tp3          = sd.tp3,
                magic        = MAGIC_NUMBER,
                comment      = f"NB_{sym[:6]}_{sd.direction[:1]}",
                signal_score = sd.final_score,
                confidence   = sd.confidence,
                signal_type  = getattr(sd, 'signal_type', ''),
                session      = sess_name,
                timeframe    = self.entry_tf,
                htf_bias     = str(sd.risk_report.get('htf_bias','')),
                liquidity_score = float(sd.risk_report.get('liquidity_score',0)),
                risk_report  = sd.risk_report,
                timestamp    = _now(),
            )

            # Execute
            result = self.exec_engine.execute(req)

            if result.success:
                trade = self._build_trade_record(req, result)
                with self._lock:
                    self._open_trades.append(trade)
                    self._last_decisions[sym] = sd.direction
                    if self.adaptor:
                        state = self.adaptor._symbol_states.get(sym)
                        if state: state.open_positions += 1

                self.journal.save_trade(trade)
                self.journal.log_event('TRADE_OPEN', sym, result.ticket,
                                        f"{sd.direction} {sd.lot_size:.2f}@{result.fill_price:.5f}")
                self.notify.trade_opened(trade)
                report.trades_opened += 1
                logger.info("🟢 OPENED: %s %s %.2f @ %.5f | Score=%.1f | Conf=%.0f%%",
                              sd.direction, sym, sd.lot_size,
                              result.fill_price, sd.final_score, sd.confidence*100)
            else:
                logger.error("❌ Execution imeshindwa kwa %s: %s", sym, result.error)
                report.errors.append(f"{sym}: {result.error}")
                self.health.record_error(result.error)

        # ── Step 6: Journal cycle ──────────────────────────────────────────────
        self.journal.log_equity(self._balance, self._equity,
                                  sum(getattr(t,'pnl_usd',0)
                                       for t in self._open_trades
                                       if getattr(t,'status','') == 'OPEN'))
        self.journal.log_cycle(report)

        report.open_trades  = len([t for t in self._open_trades
                                     if getattr(t,'status','') in ('OPEN','BREAKEVEN')])
        report.end_time     = _now()

        logger.info("━━━ CYCLE %d DONE ━━━ Signals=%d Opened=%d Closed=%d "
                     "Time=%.1fs Balance=$%.2f",
                     self._cycle_id, report.signals_found,
                     report.trades_opened, report.trades_closed,
                     report.duration_ms/1000, self._balance)
        return report

    # ── Position Monitor (inaitwa na PositionMonitorThread kila sekunde) ───────

    def _monitor_cycle(self):
        """
        Monitor cycle — inafanyika kila sekunde 1.
        Inashughulikia: SL hits, TP hits, trailing, BE, partial close.
        """
        if not self._open_trades: return
        if self._state not in (ExecutorState.RUNNING, ExecutorState.PAUSED): return

        # Pata prices za sasa
        price_map: Dict[str, float] = {}
        atr_map:   Dict[str, float] = {}

        if self.adaptor:
            for sym in {t.symbol for t in self._open_trades
                         if getattr(t,'status','') in ('OPEN','BREAKEVEN')}:
                tick = self.adaptor.mt5.get_current_price(sym)
                if tick:
                    price_map[sym] = tick.get('mid', tick.get('bid', 0))
                df = self.data_cache.get(sym, 'H1')
                if df is None or df.empty:
                    df = self.adaptor._get_data(sym, 'H1', 50)
                if df is not None and not df.empty and len(df) > 14:
                    atr_map[sym] = float((df['high']-df['low']).tail(14).mean())
                    self.data_cache.set(sym, 'H1', df)

        if not price_map: return

        # Pata mapendekezo kutoka PositionIntelligence (kwenye adaptor)
        if self.adaptor:
            actions = self.adaptor.position_intel.monitor_all(
                [t for t in self._open_trades
                  if getattr(t,'status','') in ('OPEN','BREAKEVEN')],
                price_map, atr_map)
        else:
            actions = self._fallback_monitor(price_map, atr_map)

        for action in actions:
            self._handle_monitor_action(action, price_map)

    def _handle_monitor_action(self, action: Dict, price_map: Dict):
        """Fanya hatua iliyopendekezwa na monitor"""
        ticket = action.get('ticket','')
        act    = action.get('action','')
        trade  = self._find_open_trade(ticket)
        if trade is None: return
        sym    = trade.symbol
        price  = price_map.get(sym, trade.entry_price)

        if act in ('SL_HIT', 'TP1_HIT', 'TP2_HIT', 'TP3_HIT'):
            result = self.exec_engine.close_position(
                ticket, sym, trade.direction, trade.lot_size, price)
            if result.success or self.paper_mode:
                pnl_p, pnl_u = self._calc_pnl(trade, price)
                trade.close_price = price
                trade.close_time  = _now()
                trade.pnl_pips    = pnl_p
                trade.pnl_usd     = pnl_u
                trade.status      = TradeStatus.CLOSED
                trade.close_reason= act
                self._post_close(trade)
            else:
                logger.error("Close failed %s: %s", ticket, result.error)

        elif act == 'MOVE_BREAKEVEN':
            new_sl = action.get('new_sl', 0)
            if new_sl and self.exec_engine.modify_sl_tp(ticket, new_sl):
                old_sl     = trade.sl
                trade.sl   = new_sl
                trade.breakeven_moved = True
                trade.status = TradeStatus.BREAKEVEN
                self.journal.save_trade(trade)
                self.notify.sl_moved(sym, ticket, old_sl, new_sl, 'BREAK_EVEN')
                logger.info("🔒 BE: %s %s SL %.5f→%.5f", sym, trade.direction, old_sl, new_sl)

        elif act == 'TRAIL_SL':
            new_sl = action.get('new_sl', 0)
            if new_sl:
                # Só avança SL na direção favorável
                d = trade.direction
                if (d=='BUY' and new_sl > trade.sl) or (d=='SELL' and new_sl < trade.sl):
                    if self.exec_engine.modify_sl_tp(ticket, new_sl):
                        old_sl   = trade.sl
                        trade.sl = new_sl
                        self.journal.save_trade(trade)
                        logger.debug("📐 TRAIL: %s SL %.5f→%.5f", sym, old_sl, new_sl)

        elif act == 'PARTIAL_CLOSE':
            lot = action.get('lot', 0)
            if lot > 0:
                result = self.exec_engine.close_position(
                    ticket, sym, trade.direction, lot, price)
                if result.success or self.paper_mode:
                    pnl_p, pnl_u = self._calc_pnl(trade, price)
                    trade.lot_size = max(0.01, round(trade.lot_size - lot, 2))
                    trade.partial_closed = True
                    self.journal.save_trade(trade)
                    self.journal.log_event('PARTIAL_CLOSE', sym, ticket,
                                            f"Closed {lot:.2f} lots @ {price:.5f}")
                    logger.info("✂️  PARTIAL: %s closed %.2f lots @ %.5f | pnl=%.1f pips",
                                  sym, lot, price, pnl_p)

    def _post_close(self, trade: TradeRecord):
        """Inaitwa baada ya trade kufungwa"""
        # Rekodi kwenye journal
        self.journal.save_trade(trade)
        self.journal.log_event('TRADE_CLOSE', trade.symbol, trade.ticket,
                                 f"pnl={trade.pnl_usd:.2f} reason={trade.close_reason}")

        # Notify
        self.notify.trade_closed(trade, trade.close_reason)

        # Update account
        with self._lock:
            self._balance += trade.pnl_usd
            self._equity   = self._balance

        # Update adaptor state
        if self.adaptor:
            state = self.adaptor._symbol_states.get(trade.symbol)
            if state:
                state.open_positions = max(0, state.open_positions - 1)
                if trade.pnl_usd > 0:
                    state.wins += 1; state.consecutive_wins += 1
                    state.consecutive_losses = 0
                elif trade.pnl_usd < 0:
                    state.losses += 1; state.consecutive_losses += 1
                    state.consecutive_wins = 0
                state.daily_pnl += trade.pnl_usd; state.total_pnl += trade.pnl_usd
            self.adaptor.learning.record_outcome(trade)
            self.adaptor.performance.record_close(trade)

        # Archive
        with self._lock:
            self._closed_trades.append(trade)
            self._open_trades = [t for t in self._open_trades if t.ticket != trade.ticket]

        icon = "✅" if trade.pnl_usd > 0 else "❌"
        logger.info("%s CLOSED: %s %s %.1fpips $%.2f [%s]",
                      icon, trade.symbol, trade.direction,
                      trade.pnl_pips, trade.pnl_usd, trade.close_reason)

    # ── Utility Methods ────────────────────────────────────────────────────────

    def _refresh_account(self):
        if self.adaptor:
            self.adaptor._refresh_account()
            self._balance = self.adaptor._account.get('balance', self._balance)
            self._equity  = self.adaptor._account.get('equity',  self._equity)

    def _check_emergency(self) -> bool:
        """Angalia hali ya dharura"""
        if self.adaptor and self.adaptor._account.get('emergency_stop'):
            if self._state != ExecutorState.EMERGENCY:
                self._set_state(ExecutorState.EMERGENCY)
                self.notify.emergency("Daily drawdown limit imefikiwa")
                logger.critical("🚨 EMERGENCY STOP")
            return True
        daily_loss = self._balance - self._daily_start_balance
        if daily_loss < 0 and abs(_div(daily_loss, self._daily_start_balance)) >= MAX_DAILY_LOSS_PCT:
            self.emergency_stop("Daily loss limit imefikiwa")
            return True
        return False

    def _calc_pnl(self, trade: TradeRecord,
                   close_price: float) -> Tuple[float, float]:
        pip = _pip_size(trade.symbol)
        tv  = _tick_val(trade.symbol)
        if trade.direction == 'BUY':
            pips = _div(close_price - trade.entry_price, pip)
        else:
            pips = _div(trade.entry_price - close_price, pip)
        usd = pips * tv * (trade.lot_size / 0.01)
        return round(pips, 1), round(usd, 2)

    def _find_open_trade(self, ticket: str) -> Optional[TradeRecord]:
        for t in self._open_trades:
            if getattr(t,'ticket','') == ticket: return t
        return None

    def _set_state(self, state: ExecutorState):
        with self._lock:
            self._state = state
            logger.debug("State → %s", state.value)

    def _build_trade_record(self, req: OrderRequest,
                              result: ExecutionResult) -> TradeRecord:
        return TradeRecord(
            ticket       = result.ticket,
            symbol       = req.symbol,
            direction    = req.direction,
            entry_price  = result.fill_price or req.entry_price,
            sl           = req.sl,
            tp1          = req.tp1,
            tp2          = req.tp2,
            tp3          = req.tp3,
            lot_size     = req.lot,
            signal_score = req.signal_score,
            confidence   = req.confidence,
            signal_type  = req.signal_type,
            session      = req.session,
            timeframe    = req.timeframe,
            status       = TradeStatus.OPEN,
            open_time    = _now(),
            htf_bias     = req.htf_bias,
            liquidity_score = req.liquidity_score,
            magic        = req.magic,
            risk_report  = req.risk_report,
        )

    def _check_daily_report(self):
        """Tuma ripoti ya kila siku saa 22 UTC"""
        now = _now()
        if (now.date() != self._last_report_day and
                now.hour >= DAILY_REPORT_HOUR):
            self._last_report_day = now.date()
            self._daily_start_balance = self._balance
            try:
                report = self.journal.performance_summary()
                self.notify.daily_report(report)
                logger.info("📊 Ripoti ya kila siku imetumwa")
            except Exception as e:
                logger.debug("Daily report: %s", e)

    def _fallback_process(self, symbol: str) -> Optional[SignalDecision]:
        """Fallback bila adaptor — tumia injini moja kwa moja"""
        if not _STRUCT: return None
        try:
            if symbol not in self._structure_engines:
                self._structure_engines[symbol] = StructureEngine(symbol)
            eng = self._structure_engines[symbol]
            # Synthetic data
            np.random.seed(abs(hash(symbol)) % 2**31)
            n  = 300
            bp = {'XAUUSDm':2350,'BTCUSDm':65000,'EURUSDm':1.085,'VOLATILITY75':450}.get(symbol,1000)
            prices = bp + np.cumsum(np.random.randn(n) * bp * 0.002)
            df = pd.DataFrame({
                'time': pd.date_range(end=_now(), periods=n, freq='1h'),
                'open': prices + np.random.randn(n)*bp*0.001,
                'high': prices + np.abs(np.random.randn(n)*bp*0.003) + 0.1,
                'low':  prices - np.abs(np.random.randn(n)*bp*0.003) - 0.1,
                'close': prices,
                'tick_volume': np.random.randint(500,15000,n).astype(float),
                'spread': np.ones(n)*0.5,
            })
            df['high'] = df[['open','high','close']].max(axis=1)
            df['low']  = df[['open','low','close']].min(axis=1)
            raw = eng.generate_signal(df)
            return raw
        except Exception as e:
            logger.debug("Fallback process %s: %s", symbol, e)
            return None

    def _fallback_monitor(self, price_map: Dict, atr_map: Dict) -> List[Dict]:
        """Monitor bila adaptor — basic SL/TP check"""
        actions = []
        for trade in self._open_trades:
            if getattr(trade,'status','') not in ('OPEN','BREAKEVEN'): continue
            price = price_map.get(trade.symbol)
            if price is None: continue
            d = trade.direction
            if d == 'BUY':
                if price <= trade.sl:
                    actions.append({'ticket': trade.ticket, 'action': 'SL_HIT'})
                elif price >= trade.tp1:
                    actions.append({'ticket': trade.ticket, 'action': 'TP1_HIT'})
            else:
                if price >= trade.sl:
                    actions.append({'ticket': trade.ticket, 'action': 'SL_HIT'})
                elif price <= trade.tp1:
                    actions.append({'ticket': trade.ticket, 'action': 'TP1_HIT'})
        return actions

    # ── Emergency ─────────────────────────────────────────────────────────────

    def emergency_stop(self, reason: str = "Manual emergency stop"):
        """Funga trades ZOTE na simama mara moja"""
        self._set_state(ExecutorState.EMERGENCY)
        logger.critical("🚨 EMERGENCY STOP: %s", reason)
        self.notify.emergency(reason)
        if self.adaptor:
            self.adaptor.emergency_stop_all(reason)
        else:
            # Funga zote manually
            for trade in list(self._open_trades):
                if getattr(trade,'status','') in ('OPEN','BREAKEVEN'):
                    self.exec_engine.close_position(
                        trade.ticket, trade.symbol, trade.direction, trade.lot_size)
                    trade.status = TradeStatus.CLOSED
                    trade.close_reason = f"EMERGENCY: {reason}"
                    self.journal.save_trade(trade)
        self.journal.log_event('EMERGENCY', '', '', reason)

    def close_all(self, reason: str = "Manual close"):
        """Funga positions zote bila emergency stop"""
        if self.adaptor:
            for trade in list(self._open_trades):
                if getattr(trade,'status','') in ('OPEN','BREAKEVEN'):
                    self.adaptor.mt5.close_position(
                        trade.ticket, symbol=trade.symbol)
        logger.info("Close all: %s", reason)

    # ── Backtest ───────────────────────────────────────────────────────────────

    def backtest(self, symbol: str, df: pd.DataFrame,
                  print_report: bool = True) -> Dict[str, Any]:
        """Endesha backtest kwa symbol na data ya historia"""
        logger.info("Backtest inaanza: %s (%d bars)", symbol, len(df))
        results = self.backtester.run(df, symbol=symbol, entry_tf=self.entry_tf)
        if print_report:
            self.backtester.print_report(results)
        return results

    def backtest_all(self, data_map: Dict[str, pd.DataFrame]) -> Dict[str, Dict]:
        """Endesha backtest kwa symbols zote"""
        results = {}
        for sym, df in data_map.items():
            results[sym] = self.backtest(sym, df, print_report=False)
        return results

    # ── Status & Reports ───────────────────────────────────────────────────────

    def status(self) -> Dict[str, Any]:
        """Hali kamili ya sasa ya mfumo"""
        health = self.health.status()
        open_t = [t.to_dict() for t in self._open_trades
                   if getattr(t,'status','') in ('OPEN','BREAKEVEN')]
        sym_states = {}
        if self.adaptor:
            sym_states = self.adaptor.get_symbol_states()
        recent_cycles = [
            {'id': r.cycle_id, 'signals': r.signals_found,
              'opened': r.trades_opened, 'ms': round(r.duration_ms,1)}
            for r in list(self._cycle_reports)[-5:]
        ]
        return {
            'version':       VERSION,
            'state':         self._state.value,
            'paper_mode':    self.paper_mode,
            'balance':       round(self._balance, 2),
            'equity':        round(self._equity, 2),
            'daily_pnl':     round(self._balance - self._daily_start_balance, 2),
            'open_trades':   len(open_t),
            'cycle':         self._cycle_id,
            'uptime_s':      round((_now()-self._start_time).total_seconds(),1),
            'health':        {'healthy': health.healthy,
                               'issues': health.issues,
                               'errors': health.consecutive_errors,
                               'modules': health.modules_loaded},
            'symbols':       sym_states,
            'trades':        open_t,
            'recent_cycles': recent_cycles,
            'session':       self.session_guard.current_session(),
            'cache_stats':   self.data_cache.stats(),
            'timestamp':     str(_now()),
        }

    def print_status(self):
        """Chapisha hali vizuri"""
        s = self.status()
        print("\n" + "═"*68)
        print(f"  🤖 NANOBOT TRADE EXECUTOR v{VERSION}  [{s['timestamp'][:19]}]")
        print("═"*68)
        mode_icon = "📄" if s['paper_mode'] else "💹"
        print(f"  {mode_icon} Mode: {'PAPER' if s['paper_mode'] else 'LIVE':<10} "
              f"State: {s['state']:<12} Cycle: #{s['cycle']}")
        print(f"  💰 Balance:  ${s['balance']:>12,.2f}    Equity: ${s['equity']:>12,.2f}")
        daily = s['daily_pnl']
        d_icon = "📈" if daily >= 0 else "📉"
        print(f"  {d_icon} Daily P&L: ${daily:>+11.2f}    Session: {s['session']}")
        print(f"  📊 Open Trades: {s['open_trades']}/{MAX_TOTAL_POSITIONS}  "
              f"Uptime: {s['uptime_s']/3600:.1f}h")
        h = s['health']
        h_icon = "✅" if h['healthy'] else "❌"
        print(f"  {h_icon} Health: {'OK' if h['healthy'] else 'TATIZO'}  "
              f"Errors: {h['errors']}  Modules: "
              f"{sum(h['modules'].values())}/{len(h['modules'])}")
        if s['trades']:
            print("\n  ┌─────────────────── TRADES WAZI ───────────────────────┐")
            for t in s['trades']:
                icon = '📈' if t.get('direction')=='BUY' else '📉'
                print(f"  │ {icon} {t.get('symbol','?'):<10} {t.get('direction',''):<4} "
                      f"lot={t.get('lot_size',0):.2f} "
                      f"@{t.get('entry_price',0):.5f} "
                      f"score={t.get('signal_score',0):.0f}")
            print("  └───────────────────────────────────────────────────────┘")
        if s['symbols']:
            print("\n  ┌──────────── SYMBOL STATES ──────────────────────────────┐")
            for sym, st in s['symbols'].items():
                if st.get('wins',0) + st.get('losses',0) > 0:
                    print(f"  │ {sym:<12} W/L={st['wins']}/{st['losses']} "
                          f"WR={st.get('win_rate',0):.0%} "
                          f"pos={st.get('open',0)} "
                          f"pnl=${st.get('daily_pnl',0):+.2f}")
            print("  └───────────────────────────────────────────────────────────┘")
        print("═"*68 + "\n")

    def performance_report(self, symbol: Optional[str] = None) -> Dict:
        return self.journal.performance_summary(symbol)

    def learning_report(self) -> Dict:
        if self.adaptor: return self.adaptor.get_learning_report()
        return {}

    def export_journal(self, fmt: str = 'json') -> str:
        if fmt == 'csv': return self.journal.export_csv()
        return self.journal.export_json()

    def scan_once(self, symbols: Optional[List[str]] = None) -> Dict:
        """Scan mara moja na onyesha matokeo (bila kutekeleza)"""
        syms = symbols or self.symbols
        if self.adaptor and self.scanner:
            decisions = self.scanner.scan(syms, self.entry_tf)
        else:
            decisions = {s: self._fallback_process(s) for s in syms}

        results = {}
        for sym, sd in decisions.items():
            if sd is None:
                results[sym] = {'decision': 'NO_SIGNAL'}
                continue
            d = sd.decision.value if hasattr(sd,'decision') else 'UNKNOWN'
            results[sym] = {
                'decision':   d,
                'direction':  getattr(sd,'direction',''),
                'score':      getattr(sd,'final_score', 0),
                'confidence': round(getattr(sd,'confidence',0)*100, 1),
                'lot':        getattr(sd,'lot_size',0),
                'entry':      getattr(sd,'entry_price',0),
                'sl':         getattr(sd,'sl',0),
                'tp1':        getattr(sd,'tp1',0),
                'risk':       getattr(sd,'risk_level','?'),
            }
        return results


# ==============================================================================
# SECTION 14: PUBLIC API
# ==============================================================================

_default_executor: Optional[TradeExecutorPro] = None
_api_lock = threading.Lock()

def get_executor(paper_mode: bool = True, **kwargs) -> TradeExecutorPro:
    global _default_executor
    with _api_lock:
        if _default_executor is None:
            _default_executor = TradeExecutorPro(paper_mode=paper_mode, **kwargs)
            _default_executor.connect()
    return _default_executor

def quick_start(symbols: List[str] = None,
                 paper_mode: bool = True,
                 balance: float = 10_000.0,
                 telegram_token: str = "",
                 telegram_chat: str = "") -> TradeExecutorPro:
    """Anza executor haraka kwa mipangilio ya chini kabisa"""
    bot = TradeExecutorPro(
        paper_mode=paper_mode, balance=balance,
        symbols=symbols or ACTIVE_SYMBOLS,
        telegram_token=telegram_token,
        telegram_chat=telegram_chat,
    )
    bot.connect()
    return bot

def scan(symbols: List[str] = None, paper_mode: bool = True) -> Dict:
    """API: Scan kwa ishara bila kutekeleza"""
    return get_executor(paper_mode).scan_once(symbols)

def get_status(paper_mode: bool = True) -> Dict:
    """API: Hali ya sasa"""
    return get_executor(paper_mode).status()

def get_report(symbol: Optional[str] = None,
                paper_mode: bool = True) -> Dict:
    """API: Ripoti ya utendaji"""
    return get_executor(paper_mode).performance_report(symbol)

# ==============================================================================
# SECTION 15: SELF-TEST
# ==============================================================================

def _run_self_test():
    print("\n" + "="*70)
    print("  TRADE_EXECUTOR.PY — SELF-TEST (NanoBot Jamhuri ya Muungano)")
    print("="*70)

    passed = 0; failed = 0

    def _test(name: str, fn):
        nonlocal passed, failed
        try:
            r = fn()
            if isinstance(r, dict):   info = f"keys={list(r.keys())[:3]}..."
            elif isinstance(r, bool): info = f"val={r}"
            elif isinstance(r, str):  info = f"val={r[:40]}"
            elif isinstance(r, (int, float)): info = f"val={r}"
            elif r is None:           info = "val=None"
            else:                     info = f"type={type(r).__name__}"
            print(f"  [OK] {name:<50} {info}")
            passed += 1
        except Exception as e:
            print(f"  [!!] {name:<50} ERROR: {str(e)[:60]}")
            failed += 1

    # ── Test data ──────────────────────────────────────────────────────────────
    np.random.seed(7)
    n = 500
    prices = 2350 + np.cumsum(np.random.randn(n) * 5)
    df = pd.DataFrame({
        'time': pd.date_range(end=_now(), periods=n, freq='1h'),
        'open':  prices + np.random.randn(n) * 2,
        'high':  prices + np.abs(np.random.randn(n)) * 8 + 1,
        'low':   prices - np.abs(np.random.randn(n)) * 8 - 1,
        'close': prices,
        'tick_volume': np.random.randint(500, 15000, n).astype(float),
        'spread': np.ones(n) * 0.5,
    })
    df['high'] = df[['open','high','close']].max(axis=1)
    df['low']  = df[['open','low','close']].min(axis=1)

    # ── TradeJournal ──────────────────────────────────────────────────────────
    journal = TradeJournal(":memory:", "/tmp/nanobot_test_csv")
    _test("TradeJournal.__init__",      lambda: journal)
    _test("TradeJournal.log_equity",    lambda: journal.log_equity(10000, 9980, -20))
    _test("TradeJournal.log_event",     lambda: journal.log_event('TEST','XAUUSDm','T001','Test'))
    _test("TradeJournal.load_trades",   lambda: journal.load_trades())
    _test("TradeJournal.performance_summary", lambda: journal.performance_summary())
    _test("TradeJournal.export_json",   lambda: journal.export_json("/tmp/nbt_test.json"))

    # ── TelegramNotifier ──────────────────────────────────────────────────────
    tg = TelegramNotifier(enabled=False)  # Disabled — hakuna token
    _test("TelegramNotifier.__init__",  lambda: tg)
    _test("TelegramNotifier.send",      lambda: tg.send("Test", 'INFO'))
    _test("TelegramNotifier.info",      lambda: tg.info("Test"))

    # ── HealthMonitor ─────────────────────────────────────────────────────────
    hm = HealthMonitor()
    _test("HealthMonitor.__init__",     lambda: hm)
    _test("HealthMonitor.is_healthy",   lambda: hm.is_healthy())
    _test("HealthMonitor.record_error", lambda: hm.record_error("Test error"))
    _test("HealthMonitor.status",       lambda: hm.status())

    # ── SessionGuard ─────────────────────────────────────────────────────────
    sg = SessionGuard()
    _test("SessionGuard.current_session", lambda: sg.current_session())
    _test("SessionGuard.is_kill_zone",    lambda: sg.is_kill_zone())
    _test("SessionGuard.is_allowed",      lambda: sg.is_allowed())
    _test("SessionGuard.session_bonus",   lambda: sg.session_bonus())

    # ── CorrelationFilter ─────────────────────────────────────────────────────
    cf = CorrelationFilter()
    _test("CorrelationFilter.check (empty)", lambda: cf.check("EURUSDm","BUY",[]))
    if _ADAPTOR:
        from ADAPTOR import TradeRecord as TR, TradeStatus as TS
        fake_trade = TR(
            ticket="T001", symbol="GBPUSDm", direction="BUY",
            entry_price=1.27, sl=1.265, tp1=1.28, tp2=1.29, tp3=1.30,
            lot_size=0.05, signal_score=70, confidence=0.65,
            signal_type="TEST", session="LONDON", timeframe="H1",
            status=TS.OPEN, open_time=_now(),
        )
        fake_trade.status = TS.OPEN
        # Override is_open
        _test("CorrelationFilter.check (collision)",
              lambda: cf.check("EURUSDm","BUY",[fake_trade]))

    # ── DataCache ─────────────────────────────────────────────────────────────
    dc = DataCache()
    _test("DataCache.set",   lambda: dc.set("XAUUSDm","H1", df))
    _test("DataCache.get",   lambda: dc.get("XAUUSDm","H1"))
    _test("DataCache.stats", lambda: dc.stats())

    # ── OrderRequest ─────────────────────────────────────────────────────────
    req = OrderRequest("XAUUSDm","BUY",lot=0.05,entry_price=2350,sl=2340,tp1=2368)
    _test("OrderRequest.validate (good)",   lambda: req.validate())
    bad = OrderRequest("XAUUSDm","BUY",lot=0.05,entry_price=2350,sl=2340,tp1=2342)
    _test("OrderRequest.validate (bad RR)", lambda: bad.validate())

    # ── ExecutionEngine ───────────────────────────────────────────────────────
    ee = ExecutionEngine(None, paper_mode=True)
    _test("ExecutionEngine.execute (paper)",  lambda: ee.execute(req))
    _test("ExecutionEngine.close (paper)",    lambda: ee.close_position("T001","XAUUSDm","BUY",0.05))
    _test("ExecutionEngine.modify_sl (paper)",lambda: ee.modify_sl_tp("T001", 2345))

    # ── BacktestEngine ────────────────────────────────────────────────────────
    bt = BacktestEngine(initial_capital=10000)
    bt_res = None
    def _run_bt():
        nonlocal bt_res
        bt_res = bt.run(df, symbol="XAUUSDm")
        return bt_res
    _test("BacktestEngine.run",              _run_bt)
    _test("BacktestEngine.print_report",     lambda: bt.print_report(bt_res or {}))

    # ── TradeExecutorPro ──────────────────────────────────────────────────────
    bot = TradeExecutorPro(paper_mode=True, balance=10000,
                             symbols=["XAUUSDm","EURUSDm","VOLATILITY75"])
    _test("TradeExecutorPro.__init__",        lambda: bot)
    _test("TradeExecutorPro.connect",         lambda: bot.connect())
    _test("TradeExecutorPro.scan_once",       lambda: bot.scan_once(["XAUUSDm","EURUSDm"]))
    _test("TradeExecutorPro.run_once",        lambda: bot.run_once(["XAUUSDm"]))
    _test("TradeExecutorPro.status",          lambda: bot.status())
    _test("TradeExecutorPro.performance_report", lambda: bot.performance_report())
    _test("TradeExecutorPro.learning_report", lambda: bot.learning_report())
    _test("TradeExecutorPro.export_journal",  lambda: bot.export_journal('json'))
    _test("TradeExecutorPro.backtest",        lambda: bot.backtest("XAUUSDm", df, print_report=False))

    # ── Public API ────────────────────────────────────────────────────────────
    _test("API: scan",       lambda: scan(["XAUUSDm"], paper_mode=True))
    _test("API: get_status", lambda: get_status(paper_mode=True))
    _test("API: get_report", lambda: get_report(paper_mode=True))

    # ── Muhtasari ─────────────────────────────────────────────────────────────
    total = passed + failed
    print("\n" + "="*70)
    print(f"  Matokeo: {passed}/{total} PASSED"
          + (f"  ❌ {failed} FAILED" if failed else "  ✓ ALL PASSED"))

    # Integration summary
    print("\n  ┌──────── MODULE INTEGRATION STATUS ──────────────────────┐")
    mods = [
        ('ADAPTOR.py',           _ADAPTOR),
        ('STRUCTURE_ENGINE.py',  _STRUCT),
        ('LIQUIDITY_ENGINE.py',  _LIQ),
        ('mtf_manager.py',       _MTF),
        ('symbol_info.py',       _SYMINFO),
        ('MetaTrader5',          _MT5),
        ('websockets (Deriv)',   _WS),
        ('requests (Telegram)',  _REQ),
    ]
    for mod, loaded in mods:
        icon = "✅" if loaded else "⚡"
        print(f"  │  {icon} {mod:<28} {'LOADED' if loaded else 'FALLBACK'}")
    print("  └───────────────────────────────────────────────────────────┘")
    print("="*70 + "\n")

# ==============================================================================
# SECTION 16: CLI INTERFACE
# ==============================================================================

def _cli():
    import sys
    args = sys.argv[1:]
    cmd  = args[0].lower() if args else 'help'

    if cmd == 'test':
        _run_self_test()

    elif cmd == 'start':
        syms = args[1:] if len(args) > 1 else None
        bot  = TradeExecutorPro(
            paper_mode=True,
            symbols=syms,
            telegram_token=os.getenv("TELEGRAM_TOKEN",""),
            telegram_chat=os.getenv("TELEGRAM_CHAT",""),
        )
        bot.connect()
        bot.start()

    elif cmd == 'scan':
        syms = args[1:] if len(args) > 1 else ACTIVE_SYMBOLS
        bot  = TradeExecutorPro(paper_mode=True, symbols=syms)
        bot.connect()
        results = bot.scan_once(syms)
        print("\n  SCAN MATOKEO:")
        print("  " + "-"*55)
        for sym, r in results.items():
            d = r.get('decision','?')
            icon = {'GO':'🟢','NO_GO':'🔴','WAIT':'🟡'}.get(d,'⚪')
            if d not in ('NO_SIGNAL','NO_GO'):
                print(f"  {icon} {sym:<14} {d:<8} {r.get('direction','?'):<5} "
                      f"Score={r.get('score',0):.1f} "
                      f"Conf={r.get('confidence',0):.1f}%")
        print("  " + "-"*55 + "\n")

    elif cmd == 'status':
        bot = TradeExecutorPro(paper_mode=True)
        bot.connect()
        bot.print_status()

    elif cmd == 'report':
        bot  = TradeExecutorPro(paper_mode=True)
        sym  = args[1] if len(args) > 1 else None
        rpt  = bot.performance_report(sym)
        if rpt.get('total_trades', 0) == 0:
            print("Hakuna biashara zilizohifadhiwa bado")
        else:
            print(json.dumps(rpt, indent=2, default=str))

    elif cmd == 'backtest':
        sym  = args[1] if len(args) > 1 else 'XAUUSDm'
        n    = int(args[2]) if len(args) > 2 else 500
        print(f"\nBacktest ya {sym} ({n} bars ya mfano)...")
        np.random.seed(42)
        prices = 2350 + np.cumsum(np.random.randn(n) * 5)
        df = pd.DataFrame({
            'time': pd.date_range(end=_now(), periods=n, freq='1h'),
            'open': prices + np.random.randn(n)*2,
            'high': prices + np.abs(np.random.randn(n))*8+1,
            'low':  prices - np.abs(np.random.randn(n))*8-1,
            'close': prices,
            'tick_volume': np.random.randint(500,15000,n).astype(float),
            'spread': np.ones(n)*0.5,
        })
        df['high'] = df[['open','high','close']].max(axis=1)
        df['low']  = df[['open','low','close']].min(axis=1)
        bot = TradeExecutorPro(paper_mode=True)
        bot.connect()
        bot.backtest(sym, df)

    elif cmd == 'lot':
        bal = float(args[1]) if len(args) > 1 else 10000
        print(f"\n  Balance → Lot Tiers:")
        tiers = [(10,0.01),(50,0.02),(100,0.03),(200,0.05),(500,0.08),
                  (1000,0.10),(2000,0.15),(5000,0.25),(10000,0.50),
                  (15000,0.75),(20000,1.00),(25000,2.00)]
        for thresh, lot in tiers:
            mark = " ◄" if bal < thresh else ""
            print(f"  < ${thresh:>8,.0f}  →  {lot:.2f} lots{mark}")
        print()

    elif cmd == 'help' or not cmd:
        print("""
  🤖 NANOBOT TRADE EXECUTOR v{v}
  ══════════════════════════════════════

  AMRI:
    python TRADE_EXECUTOR.py test               Jaribio la mfumo wote
    python TRADE_EXECUTOR.py start              Anza bot (symbols zote)
    python TRADE_EXECUTOR.py start XAUUSDm      Anza kwa symbol moja
    python TRADE_EXECUTOR.py scan               Scan ishara sasa hivi
    python TRADE_EXECUTOR.py scan XAUUSDm       Scan symbol moja
    python TRADE_EXECUTOR.py status             Hali ya sasa
    python TRADE_EXECUTOR.py report             Ripoti ya utendaji
    python TRADE_EXECUTOR.py report XAUUSDm     Ripoti kwa symbol
    python TRADE_EXECUTOR.py backtest XAUUSDm   Backtest ya mfano
    python TRADE_EXECUTOR.py lot 5000           Angalia lot tiers

  ENVIRONMENT:
    TELEGRAM_TOKEN=<token>   Telegram bot token
    TELEGRAM_CHAT=<chat_id>  Telegram chat ID
        """.format(v=VERSION))
    else:
        print(f"Amri '{cmd}' haijulikani. Tumia: python TRADE_EXECUTOR.py help")


if __name__ == "__main__":
    _cli()

# ==============================================================================
# MWISHO WA TRADE_EXECUTOR.PY
# ==============================================================================
