#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║   🧠 NANOBOT AI — ADAPTOR.PY v1.0.0                                         ║
║   Adaptive Learning Engine — Ubongo wa Kujifunza na Kujiboresha             ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  KAZI YA FAILI HII:                                                          ║
║  ─────────────────                                                           ║
║  ADAPTOR.py ni "ubongo wa pili" wa NanoBot AI — anakumbuka kila kitu,        ║
║  anajifunza kutoka kwa makosa, na anaboresha maamuzi yake kila siku.         ║
║                                                                              ║
║  TOFAUTI NA AI YA KAWAIDA:                                                   ║
║  ─────────────────────────                                                   ║
║  AI ya kawaida → Inatumia rules zilizowekwa (hazibadiliki)                   ║
║  ADAPTOR        → Inabadilisha rules kulingana na matokeo ya kweli           ║
║                                                                              ║
║  VIPENGELE VIKUU 8:                                                          ║
║  ──────────────────                                                          ║
║                                                                              ║
║  1. 📚 TradeJournal — Hifadhi ya kila biashara (SQLite)                     ║
║     ✓ Kila trade inahifadhiwa na context yake kamili                        ║
║     ✓ Signal types, indicators, session, outcome                            ║
║     ✓ Query ya haraka kwa symbol/session/mode                               ║
║                                                                              ║
║  2. 🔍 MistakeClassifier — Gundua aina ya makosa                            ║
║     ✓ SL_TOO_TIGHT — SL iligonga kabla ya TP                               ║
║     ✓ WRONG_SESSION — Biashara wakati mbaya                                 ║
║     ✓ AGAINST_HTF_BIAS — Kupinga mwelekeo wa HTF                           ║
║     ✓ OVERTRADING — Biashara nyingi sana haraka                             ║
║     ✓ LOW_CONFIDENCE — Signal dhaifu ilipita filter                         ║
║     ✓ SPREAD_IGNORED — Iliingizwa wakati spread kubwa                       ║
║     ✓ FALSE_BOS — BOS ilikuwa ya uongo                                      ║
║                                                                              ║
║  3. 📏 SLTPOptimizer — Boresha SL/TP kwa symbol/session                     ║
║     ✓ Hesabu ATR multiplier bora kwa kila symbol                            ║
║     ✓ Hesabu RR ratio bora kwa kila session                                 ║
║     ✓ Ongeza/punguza buffer kulingana na win rate                           ║
║                                                                              ║
║  4. 🎯 ConfidenceCalibrator — Rekebisha confidence thresholds               ║
║     ✓ Kama signals za score 55-65 zinashinda zaidi → punguza threshold      ║
║     ✓ Kama signals za score 75+ zinashindwa → ongeza threshold              ║
║     ✓ Per-symbol calibration (V75 ≠ XAUUSDm)                               ║
║                                                                              ║
║  5. 🧩 PatternLibrary — Hifadhi patterns zilizofaulu/kushindwa              ║
║     ✓ Fingerprint ya kila signal (hash ya indicators + context)             ║
║     ✓ Tafuta patterns zinazofanana                                          ║
║     ✓ Historical win rate ya pattern kila moja                              ║
║                                                                              ║
║  6. 🛡️ DangerDetector — Gundua hali hatari                                  ║
║     ✓ Correlation overexposure                                              ║
║     ✓ News time zones                                                       ║
║     ✓ Consecutive losses pattern                                            ║
║     ✓ Volatility spikes                                                     ║
║     ✓ Session anomalies                                                     ║
║                                                                              ║
║  7. 🏦 BrokerProfiler — Jifunza tabia ya broker                             ║
║     ✓ Slippage ya kawaida kwa kila symbol                                   ║
║     ✓ Spread patterns (wakati bora/mbaya)                                   ║
║     ✓ Execution quality tracking                                            ║
║                                                                              ║
║  8. 🎛️ AdaptorEngine — Mkurugenzi mkuu anayeunganisha yote                  ║
║     ✓ Self-calibration kila biashara 50                                     ║
║     ✓ Toa "adjustments" kwa signal engine                                  ║
║     ✓ Ripoti ya kujifunza kila siku                                         ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import sqlite3
import statistics
import threading
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

# ── Optional imports ───────────────────────────────────────────────────────────
try:
    import numpy as np
    _NP = True
except ImportError:
    _NP = False

# ── CONFIG ─────────────────────────────────────────────────────────────────────
try:
    import CONFIG as cfg
    _CFG = True
except ImportError:
    _CFG = False

# ── EA_CONNECTOR ───────────────────────────────────────────────────────────────
try:
    from EA_CONNECTOR import LivePosition, CloseReason
    _EA = True
except ImportError:
    _EA = False

# ── BRIDGE_CLIENT ──────────────────────────────────────────────────────────────
try:
    from BRIDGE_CLIENT import ExecutionRecord
    _BC = True
except ImportError:
    _BC = False

# =============================================================================
# LOGGER
# =============================================================================

logger = logging.getLogger("NanoBot_Adaptor")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
        "%Y-%m-%d %H:%M:%S"
    ))
    logger.addHandler(_h)
    try:
        _fh = logging.FileHandler("adaptor.log", encoding="utf-8")
        _fh.setFormatter(logging.Formatter(
            "[%(asctime)s] %(levelname)-8s: %(message)s", "%Y-%m-%d %H:%M:%S"
        ))
        logger.addHandler(_fh)
    except Exception:
        pass
logger.setLevel(logging.DEBUG if os.getenv("NANOBOT_DEBUG") else logging.INFO)

# =============================================================================
# SEHEMU 1 ║ ENUMS NA CONSTANTS
# =============================================================================

class MistakeType(Enum):
    """Aina za makosa yanayoweza kutokea."""
    SL_TOO_TIGHT       = "sl_too_tight"       # SL iligonga haraka sana
    SL_TOO_WIDE        = "sl_too_wide"         # SL ilikuwa mbali sana — pesa nyingi zikapotea
    WRONG_SESSION      = "wrong_session"       # Biashara wakati mbaya
    AGAINST_HTF_BIAS   = "against_htf_bias"    # Kupinga mwelekeo wa H4/D1
    OVERTRADING        = "overtrading"         # Biashara nyingi sana mfululizo
    LOW_CONFIDENCE     = "low_confidence"      # Signal dhaifu ilipita filter
    SPREAD_IGNORED     = "spread_ignored"      # Spread kubwa ilipuuzwa
    FALSE_BOS          = "false_bos"           # Break of Structure ya uongo
    NO_STRUCTURE       = "no_structure"        # Hakuna structure ya wazi
    MISSING_CONFLUENCE = "missing_confluence"  # Factors chache sana
    REVENGE_TRADE      = "revenge_trade"       # Biashara baada ya hasara bila subira
    CHASING_PRICE      = "chasing_price"       # Kuingia bei iliyosogea mbali
    NONE               = "none"                # Hakuna kosa — biashara nzuri


class TradeOutcome(Enum):
    """Matokeo ya biashara."""
    WIN_TP1        = "win_tp1"       # Faida iliyofika TP1
    WIN_TP2        = "win_tp2"       # Faida iliyofika TP2
    WIN_TP3        = "win_tp3"       # Faida iliyofika TP3
    WIN_TRAILING   = "win_trailing"  # Faida kutoka trailing stop
    WIN_PARTIAL    = "win_partial"   # Faida ya sehemu
    BREAKEVEN      = "breakeven"     # Bila faida wala hasara
    LOSS_SL        = "loss_sl"       # Hasara kutoka SL
    LOSS_MANUAL    = "loss_manual"   # Hasara iliyofungwa manually
    LOSS_TIME      = "loss_time"     # Ilifungwa kwa muda (max hold)
    PENDING        = "pending"       # Bado haijafungwa


class DangerLevel(Enum):
    """Kiwango cha hatari."""
    SAFE     = "safe"
    LOW      = "low"
    MEDIUM   = "medium"
    HIGH     = "high"
    CRITICAL = "critical"


# Database settings
DB_VERSION          : int   = 1
MIN_TRADES_CALIBRATE: int   = 30    # Trades za chini zaidi kwa calibration
CALIBRATE_EVERY     : int   = 50    # Calibrate kila biashara N
PATTERN_MIN_MATCHES : int   = 5     # Matches za chini kwa pattern kuaminika
MAX_PATTERN_AGE_DAYS: int   = 90    # Sahau patterns za zamani kuliko siku hizi
WIN_RATE_TARGET     : float = 0.55  # Target win rate
CONFIDENCE_STEP     : float = 0.01  # Hatua ya kurekebisha confidence
SLTP_ADJUST_RANGE   : float = 0.30  # ±30% ya SL/TP adjustment

# =============================================================================
# SEHEMU 2 ║ DATA STRUCTURES
# =============================================================================

@dataclass
class TradeRecord:
    """
    Kumbukumbu kamili ya biashara moja — inahifadhiwa SQLite.
    Inachanganya taarifa za MT5 na AI metadata.
    """
    # ── Vitambulisho ──────────────────────────────────────────────────────────
    trade_id        : str   = ""         # UUID
    signal_id       : str   = ""
    ticket          : int   = 0
    account_id      : str   = ""

    # ── Symbol na Direction ───────────────────────────────────────────────────
    symbol          : str   = ""
    direction       : str   = ""         # BUY | SELL
    timeframe       : str   = "H1"
    mode            : str   = "INTRADAY"
    session         : str   = ""
    is_kill_zone    : bool  = False
    kill_zone_name  : str   = ""

    # ── Bei na Lot ────────────────────────────────────────────────────────────
    entry_price     : float = 0.0
    fill_price      : float = 0.0        # Bei halisi ya kujaza (inaweza tofauti)
    sl              : float = 0.0
    tp1             : float = 0.0
    tp2             : float = 0.0
    tp3             : float = 0.0
    lot             : float = 0.0
    sl_pips         : float = 0.0
    tp1_pips        : float = 0.0
    rr_ratio        : float = 0.0

    # ── AI Scores ─────────────────────────────────────────────────────────────
    confidence      : float = 0.0
    signal_score    : float = 0.0
    htf_bias        : str   = "NEUTRAL"
    signal_types    : str   = ""         # JSON list: ["MSS","FVG","BPR"]

    # ── Indicators wakati wa entry ─────────────────────────────────────────────
    atr             : float = 0.0
    atr_pips        : float = 0.0
    rsi_14          : float = 50.0
    macd_hist       : float = 0.0
    adx             : float = 0.0
    ema_trend       : str   = "NEUTRAL"
    vwap_position   : str   = "NEUTRAL"
    spread_pips     : float = 0.0
    market_regime   : str   = "unknown"
    volatility      : str   = "normal"

    # ── Structure wakati wa entry ─────────────────────────────────────────────
    last_bos        : str   = ""
    last_mss        : str   = ""
    price_zone      : str   = "NEUTRAL"
    in_ote          : bool  = False
    bpr_active      : bool  = False
    dmr             : float = 0.0
    structure_score : float = 0.0
    structure_bias  : str   = "NEUTRAL"

    # ── Wakati ───────────────────────────────────────────────────────────────
    open_time       : float = field(default_factory=time.time)
    close_time      : float = 0.0
    hold_hours      : float = 0.0

    # ── Matokeo ───────────────────────────────────────────────────────────────
    outcome         : TradeOutcome = TradeOutcome.PENDING
    close_reason    : str   = ""
    pnl_usd         : float = 0.0
    pnl_pips        : float = 0.0
    max_profit_pips : float = 0.0
    max_loss_pips   : float = 0.0
    slippage_pips   : float = 0.0

    # ── Kujifunza ─────────────────────────────────────────────────────────────
    mistake_type    : MistakeType = MistakeType.NONE
    mistake_notes   : str   = ""
    pattern_hash    : str   = ""         # Fingerprint ya signal
    lesson          : str   = ""         # Somo lililojifunzwa

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["outcome"]      = self.outcome.value
        d["mistake_type"] = self.mistake_type.value
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "TradeRecord":
        d = d.copy()
        d["outcome"]      = TradeOutcome(d.get("outcome",      "pending"))
        d["mistake_type"] = MistakeType (d.get("mistake_type", "none"))
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})

    def is_winner(self) -> bool:
        return self.pnl_usd > 0 or self.outcome in (
            TradeOutcome.WIN_TP1, TradeOutcome.WIN_TP2,
            TradeOutcome.WIN_TP3, TradeOutcome.WIN_TRAILING,
        )

    def compute_pattern_hash(self) -> str:
        """Tengeneza fingerprint ya signal kwa pattern matching."""
        factors = {
            "symbol"        : self.symbol,
            "direction"     : self.direction,
            "session"       : self.session,
            "timeframe"     : self.timeframe,
            "ema_trend"     : self.ema_trend,
            "htf_bias"      : self.htf_bias,
            "vwap_pos"      : self.vwap_position,
            "price_zone"    : self.price_zone,
            "last_bos"      : self.last_bos or "NONE",
            "last_mss"      : self.last_mss or "NONE",
            "in_ote"        : str(self.in_ote),
            "bpr_active"    : str(self.bpr_active),
            # Bucket RSI (ignore exact value)
            "rsi_bucket"    : ("HIGH" if self.rsi_14 > 60 else
                               "LOW"  if self.rsi_14 < 40 else "MID"),
            # Bucket ADX
            "adx_bucket"    : ("STRONG" if self.adx > 35 else
                               "TREND"  if self.adx > 25 else "RANGING"),
        }
        raw  = json.dumps(factors, sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()[:16]


@dataclass
class CalibrationResult:
    """Matokeo ya calibration session moja."""
    timestamp           : float = field(default_factory=time.time)
    trades_analyzed     : int   = 0
    win_rate            : float = 0.0
    avg_pnl             : float = 0.0
    profit_factor       : float = 0.0

    # Adjustments zilizofanywa
    confidence_adjustments  : Dict[str, float] = field(default_factory=dict)
    sl_multiplier_adjustments: Dict[str, float] = field(default_factory=dict)
    tp_rr_adjustments       : Dict[str, float] = field(default_factory=dict)
    session_filters_updated  : List[str] = field(default_factory=list)

    # Patterns zilizogundulika
    new_danger_patterns : List[str] = field(default_factory=list)
    profitable_patterns : List[str] = field(default_factory=list)

    summary_text        : str   = ""


@dataclass
class DangerSignal:
    """Signal ya hatari iliyogundulika."""
    level           : DangerLevel
    type            : str
    description     : str
    value           : float = 0.0
    recommendation  : str   = ""
    auto_block      : bool  = False    # Kama True, block trade otomatiki
    timestamp       : float = field(default_factory=time.time)


@dataclass
class LearningAdjustments:
    """
    Adjustments zinazotolewa na ADAPTOR kwa SIGNAL_ENGINE.
    Hizi zinabadilisha jinsi SIGNAL_ENGINE inavyofanya kazi.
    """
    # Confidence thresholds (per symbol)
    min_confidence      : Dict[str, float] = field(default_factory=dict)
    # SL multipliers (per symbol/session)
    sl_atr_mult         : Dict[str, float] = field(default_factory=dict)
    # TP ratios (per symbol/session)
    tp_rr_ratio         : Dict[str, float] = field(default_factory=dict)
    # Sessions kuepuka (per symbol)
    avoid_sessions      : Dict[str, List[str]] = field(default_factory=dict)
    # Symbol confidence multipliers
    symbol_confidence   : Dict[str, float] = field(default_factory=dict)
    # Lot size multipliers (kulingana na performance)
    lot_multipliers     : Dict[str, float] = field(default_factory=dict)
    # Global adjustments
    global_confidence_adj: float = 0.0
    cooldown_active     : bool   = False
    cooldown_reason     : str    = ""
    last_updated        : float  = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        return d

    def apply_to_signal(self, signal: Dict[str, Any]) -> Dict[str, Any]:
        """Tumia adjustments kwenye signal dict."""
        sig    = signal.copy()
        symbol = sig.get("symbol", "")
        session= sig.get("session", "")

        # Confidence adjustment
        base_conf = float(sig.get("confidence", 0.65))
        adj_conf  = base_conf + self.global_confidence_adj
        sym_adj   = self.symbol_confidence.get(symbol, 0.0)
        adj_conf += sym_adj
        sig["confidence"]       = round(max(0.0, min(1.0, adj_conf)), 3)
        sig["_conf_adjusted"]   = round(adj_conf - base_conf, 3)

        # Minimum confidence check
        min_conf = self.min_confidence.get(
            symbol, self.min_confidence.get("_global", 0.55)
        )
        sig["_min_confidence"] = min_conf

        # Lot multiplier
        lot_mult = self.lot_multipliers.get(symbol, 1.0)
        if lot_mult != 1.0:
            sig["lot"]           = round(float(sig.get("lot", 0.01)) * lot_mult, 3)
            sig["_lot_adjusted"] = lot_mult

        # SL adjustment
        sl_mult = self.sl_atr_mult.get(
            f"{symbol}_{session}", self.sl_atr_mult.get(symbol, 0.0)
        )
        if sl_mult > 0:
            sig["_sl_atr_override"] = sl_mult

        return sig


# =============================================================================
# SEHEMU 3 ║ TRADE JOURNAL (SQLite)
# =============================================================================

class TradeJournal:
    """
    Hifadhi ya kumbukumbu ya biashara zote — SQLite database.

    Schema:
    - trades        : Biashara zote (kamili)
    - patterns      : Patterns zilizotambuliwa
    - calibrations  : Historia ya calibration
    - daily_summary : Muhtasari wa kila siku
    """

    def __init__(self, db_path: str = "learning.db"):
        self.db_path = db_path
        self._lock   = threading.RLock()
        self._init_db()
        logger.info("TradeJournal imeanza: %s", db_path)

    @contextmanager
    def _conn(self):
        """Context manager ya SQLite connection."""
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA cache_size=10000")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        """Unda schema ya database."""
        with self._conn() as conn:
            conn.executescript("""
            CREATE TABLE IF NOT EXISTS trades (
                trade_id        TEXT PRIMARY KEY,
                signal_id       TEXT,
                ticket          INTEGER,
                account_id      TEXT,
                symbol          TEXT NOT NULL,
                direction       TEXT,
                timeframe       TEXT,
                mode            TEXT,
                session         TEXT,
                is_kill_zone    INTEGER DEFAULT 0,
                kill_zone_name  TEXT,
                entry_price     REAL,
                fill_price      REAL,
                sl              REAL,
                tp1             REAL,
                tp2             REAL,
                tp3             REAL,
                lot             REAL,
                sl_pips         REAL,
                tp1_pips        REAL,
                rr_ratio        REAL,
                confidence      REAL,
                signal_score    REAL,
                htf_bias        TEXT,
                signal_types    TEXT,
                atr             REAL,
                atr_pips        REAL,
                rsi_14          REAL,
                macd_hist       REAL,
                adx             REAL,
                ema_trend       TEXT,
                vwap_position   TEXT,
                spread_pips     REAL,
                market_regime   TEXT,
                volatility      TEXT,
                last_bos        TEXT,
                last_mss        TEXT,
                price_zone      TEXT,
                in_ote          INTEGER DEFAULT 0,
                bpr_active      INTEGER DEFAULT 0,
                dmr             REAL,
                structure_score REAL,
                structure_bias  TEXT,
                open_time       REAL,
                close_time      REAL,
                hold_hours      REAL,
                outcome         TEXT DEFAULT 'pending',
                close_reason    TEXT,
                pnl_usd         REAL DEFAULT 0,
                pnl_pips        REAL DEFAULT 0,
                max_profit_pips REAL DEFAULT 0,
                max_loss_pips   REAL DEFAULT 0,
                slippage_pips   REAL DEFAULT 0,
                mistake_type    TEXT DEFAULT 'none',
                mistake_notes   TEXT,
                pattern_hash    TEXT,
                lesson          TEXT,
                created_at      REAL DEFAULT (unixepoch('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_trades_symbol
                ON trades(symbol);
            CREATE INDEX IF NOT EXISTS idx_trades_session
                ON trades(session);
            CREATE INDEX IF NOT EXISTS idx_trades_outcome
                ON trades(outcome);
            CREATE INDEX IF NOT EXISTS idx_trades_open_time
                ON trades(open_time);
            CREATE INDEX IF NOT EXISTS idx_trades_pattern
                ON trades(pattern_hash);
            CREATE INDEX IF NOT EXISTS idx_trades_mistake
                ON trades(mistake_type);

            CREATE TABLE IF NOT EXISTS patterns (
                pattern_hash    TEXT PRIMARY KEY,
                symbol          TEXT,
                direction       TEXT,
                session         TEXT,
                timeframe       TEXT,
                description     TEXT,
                total_trades    INTEGER DEFAULT 0,
                winning_trades  INTEGER DEFAULT 0,
                win_rate        REAL DEFAULT 0,
                avg_pnl         REAL DEFAULT 0,
                avg_pips        REAL DEFAULT 0,
                profit_factor   REAL DEFAULT 0,
                first_seen      REAL,
                last_seen       REAL,
                is_dangerous    INTEGER DEFAULT 0,
                is_profitable   INTEGER DEFAULT 0,
                notes           TEXT
            );

            CREATE TABLE IF NOT EXISTS calibrations (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp       REAL,
                trades_analyzed INTEGER,
                win_rate        REAL,
                avg_pnl         REAL,
                profit_factor   REAL,
                adjustments     TEXT,
                summary         TEXT
            );

            CREATE TABLE IF NOT EXISTS daily_summary (
                date            TEXT PRIMARY KEY,
                total_trades    INTEGER DEFAULT 0,
                winning_trades  INTEGER DEFAULT 0,
                losing_trades   INTEGER DEFAULT 0,
                win_rate        REAL DEFAULT 0,
                total_pnl       REAL DEFAULT 0,
                profit_factor   REAL DEFAULT 0,
                max_drawdown    REAL DEFAULT 0,
                best_trade      REAL DEFAULT 0,
                worst_trade     REAL DEFAULT 0,
                avg_hold_hours  REAL DEFAULT 0,
                top_symbol      TEXT,
                top_session     TEXT,
                notes           TEXT
            );

            CREATE TABLE IF NOT EXISTS broker_stats (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id      TEXT,
                symbol          TEXT,
                timestamp       REAL,
                spread_pips     REAL,
                slippage_pips   REAL,
                execution_ms    REAL,
                session         TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_broker_symbol
                ON broker_stats(account_id, symbol);

            CREATE TABLE IF NOT EXISTS meta (
                key     TEXT PRIMARY KEY,
                value   TEXT
            );
            INSERT OR IGNORE INTO meta VALUES ('version', '1');
            INSERT OR IGNORE INTO meta VALUES ('total_trades', '0');
            INSERT OR IGNORE INTO meta VALUES ('last_calibration', '0');
            """)

    # ── Write Operations ──────────────────────────────────────────────────────

    def save_trade(self, rec: TradeRecord) -> bool:
        """Hifadhi trade mpya au sasisha iliyopo."""
        if not rec.trade_id:
            import uuid
            rec.trade_id = str(uuid.uuid4())[:16]
        if not rec.pattern_hash:
            rec.pattern_hash = rec.compute_pattern_hash()

        with self._lock:
            try:
                with self._conn() as conn:
                    conn.execute("""
                        INSERT OR REPLACE INTO trades (
                            trade_id, signal_id, ticket, account_id,
                            symbol, direction, timeframe, mode,
                            session, is_kill_zone, kill_zone_name,
                            entry_price, fill_price, sl, tp1, tp2, tp3,
                            lot, sl_pips, tp1_pips, rr_ratio,
                            confidence, signal_score, htf_bias, signal_types,
                            atr, atr_pips, rsi_14, macd_hist, adx,
                            ema_trend, vwap_position, spread_pips,
                            market_regime, volatility,
                            last_bos, last_mss, price_zone,
                            in_ote, bpr_active, dmr, structure_score, structure_bias,
                            open_time, close_time, hold_hours,
                            outcome, close_reason, pnl_usd, pnl_pips,
                            max_profit_pips, max_loss_pips, slippage_pips,
                            mistake_type, mistake_notes, pattern_hash, lesson
                        ) VALUES (
                            :trade_id, :signal_id, :ticket, :account_id,
                            :symbol, :direction, :timeframe, :mode,
                            :session, :is_kill_zone, :kill_zone_name,
                            :entry_price, :fill_price, :sl, :tp1, :tp2, :tp3,
                            :lot, :sl_pips, :tp1_pips, :rr_ratio,
                            :confidence, :signal_score, :htf_bias, :signal_types,
                            :atr, :atr_pips, :rsi_14, :macd_hist, :adx,
                            :ema_trend, :vwap_position, :spread_pips,
                            :market_regime, :volatility,
                            :last_bos, :last_mss, :price_zone,
                            :in_ote, :bpr_active, :dmr, :structure_score, :structure_bias,
                            :open_time, :close_time, :hold_hours,
                            :outcome, :close_reason, :pnl_usd, :pnl_pips,
                            :max_profit_pips, :max_loss_pips, :slippage_pips,
                            :mistake_type, :mistake_notes, :pattern_hash, :lesson
                        )
                    """, rec.to_dict())
                    # Update meta
                    conn.execute(
                        "UPDATE meta SET value=CAST(CAST(value AS INT)+1 AS TEXT) "
                        "WHERE key='total_trades'"
                    )
                return True
            except Exception as e:
                logger.error("save_trade error: %s", e)
                return False

    def update_outcome(
        self, trade_id: str,
        outcome: TradeOutcome,
        pnl_usd: float, pnl_pips: float,
        close_reason: str = "",
        close_time: float = 0.0,
        hold_hours: float = 0.0,
        mistake_type: MistakeType = MistakeType.NONE,
        mistake_notes: str = "",
        max_profit_pips: float = 0.0,
        max_loss_pips: float = 0.0,
        slippage_pips: float = 0.0,
        lesson: str = "",
    ) -> bool:
        """Sasisha matokeo ya biashara baada ya kufungwa."""
        with self._lock:
            try:
                with self._conn() as conn:
                    conn.execute("""
                        UPDATE trades SET
                            outcome=:outcome, pnl_usd=:pnl_usd,
                            pnl_pips=:pnl_pips, close_reason=:close_reason,
                            close_time=:close_time, hold_hours=:hold_hours,
                            mistake_type=:mistake_type,
                            mistake_notes=:mistake_notes,
                            max_profit_pips=:max_profit, max_loss_pips=:max_loss,
                            slippage_pips=:slippage, lesson=:lesson
                        WHERE trade_id=:trade_id
                    """, {
                        "trade_id"    : trade_id,
                        "outcome"     : outcome.value,
                        "pnl_usd"     : pnl_usd,
                        "pnl_pips"    : pnl_pips,
                        "close_reason": close_reason,
                        "close_time"  : close_time or time.time(),
                        "hold_hours"  : hold_hours,
                        "mistake_type": mistake_type.value,
                        "mistake_notes": mistake_notes,
                        "max_profit"  : max_profit_pips,
                        "max_loss"    : max_loss_pips,
                        "slippage"    : slippage_pips,
                        "lesson"      : lesson,
                    })
                return True
            except Exception as e:
                logger.error("update_outcome error: %s", e)
                return False

    def save_broker_stat(self, account_id: str, symbol: str,
                          spread: float, slippage: float,
                          exec_ms: float = 0.0, session: str = "") -> None:
        """Hifadhi takwimu za broker."""
        with self._lock:
            try:
                with self._conn() as conn:
                    conn.execute("""
                        INSERT INTO broker_stats
                        (account_id, symbol, timestamp, spread_pips,
                         slippage_pips, execution_ms, session)
                        VALUES (?,?,?,?,?,?,?)
                    """, (account_id, symbol, time.time(),
                          spread, slippage, exec_ms, session))
            except Exception as e:
                logger.debug("save_broker_stat error: %s", e)

    # ── Read Operations ───────────────────────────────────────────────────────

    def get_trades(
        self,
        symbol      : str   = "",
        session     : str   = "",
        timeframe   : str   = "",
        outcome     : str   = "",
        days_back   : int   = 90,
        limit       : int   = 1000,
    ) -> List[Dict[str, Any]]:
        """Tafuta biashara na filters."""
        cutoff  = time.time() - days_back * 86400
        clauses = ["open_time >= :cutoff", "outcome != 'pending'"]
        params  = {"cutoff": cutoff}

        if symbol:
            clauses.append("symbol = :symbol")
            params["symbol"] = symbol
        if session:
            clauses.append("session = :session")
            params["session"] = session
        if timeframe:
            clauses.append("timeframe = :timeframe")
            params["timeframe"] = timeframe
        if outcome:
            clauses.append("outcome LIKE :outcome")
            params["outcome"] = f"%{outcome}%"

        where = " AND ".join(clauses)
        with self._conn() as conn:
            rows = conn.execute(
                f"SELECT * FROM trades WHERE {where} "
                f"ORDER BY open_time DESC LIMIT {limit}",
                params
            ).fetchall()
        return [dict(r) for r in rows]

    def get_stats(
        self,
        symbol   : str = "",
        session  : str = "",
        days_back: int = 30,
    ) -> Dict[str, Any]:
        """Pata takwimu za mwisho."""
        trades = self.get_trades(symbol=symbol, session=session,
                                  days_back=days_back)
        if not trades:
            return {"total": 0, "win_rate": 0.0, "avg_pnl": 0.0,
                    "profit_factor": 0.0}

        total    = len(trades)
        wins     = sum(1 for t in trades if t["pnl_usd"] > 0)
        losses   = sum(1 for t in trades if t["pnl_usd"] < 0)
        total_pnl= sum(t["pnl_usd"] for t in trades)
        avg_pnl  = total_pnl / total

        gross_win = sum(t["pnl_usd"] for t in trades if t["pnl_usd"] > 0)
        gross_los = abs(sum(t["pnl_usd"] for t in trades if t["pnl_usd"] < 0))
        pf = gross_win / gross_los if gross_los > 0 else float("inf")

        return {
            "total"           : total,
            "wins"            : wins,
            "losses"          : losses,
            "win_rate"        : round(wins / total, 3),
            "avg_pnl"         : round(avg_pnl, 2),
            "total_pnl"       : round(total_pnl, 2),
            "profit_factor"   : round(pf, 2),
            "avg_sl_pips"     : round(
                sum(t.get("sl_pips", 0) for t in trades) / total, 1),
            "avg_tp1_pips"    : round(
                sum(t.get("tp1_pips", 0) for t in trades) / total, 1),
            "avg_hold_hours"  : round(
                sum(t.get("hold_hours", 0) for t in trades) / total, 2),
        }

    def get_pattern_stats(
        self, pattern_hash: str
    ) -> Dict[str, Any]:
        """Pata takwimu za pattern maalum."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM trades WHERE pattern_hash=? "
                "AND outcome != 'pending' ORDER BY open_time DESC LIMIT 50",
                (pattern_hash,)
            ).fetchall()
        if not rows:
            return {}
        trades   = [dict(r) for r in rows]
        wins     = sum(1 for t in trades if t["pnl_usd"] > 0)
        win_rate = wins / len(trades)
        avg_pnl  = sum(t["pnl_usd"] for t in trades) / len(trades)
        return {
            "hash"      : pattern_hash,
            "total"     : len(trades),
            "win_rate"  : round(win_rate, 3),
            "avg_pnl"   : round(avg_pnl, 2),
            "profitable": win_rate >= WIN_RATE_TARGET,
        }

    def get_mistake_breakdown(self, days_back: int = 30) -> Dict[str, int]:
        """Hesabu makosa yaliyotokea."""
        cutoff = time.time() - days_back * 86400
        with self._conn() as conn:
            rows = conn.execute("""
                SELECT mistake_type, COUNT(*) as cnt
                FROM trades
                WHERE open_time >= ? AND mistake_type != 'none'
                GROUP BY mistake_type ORDER BY cnt DESC
            """, (cutoff,)).fetchall()
        return {r["mistake_type"]: r["cnt"] for r in rows}

    def get_best_session(self, symbol: str = "") -> str:
        """Pata session bora kwa win rate."""
        where = "AND symbol=?" if symbol else ""
        params = [time.time() - 30*86400]
        if symbol:
            params.append(symbol)
        with self._conn() as conn:
            rows = conn.execute(f"""
                SELECT session,
                    COUNT(*) as total,
                    SUM(CASE WHEN pnl_usd > 0 THEN 1 ELSE 0 END) as wins
                FROM trades
                WHERE open_time >= ? {where}
                    AND outcome != 'pending'
                    AND session != ''
                GROUP BY session
                HAVING total >= 5
                ORDER BY CAST(wins AS REAL)/total DESC
                LIMIT 1
            """, params).fetchone()
        return rows["session"] if rows else ""

    def get_recent_trades_count(self, minutes: float = 60.0) -> int:
        """Hesabu trades zilizofunguliwa ndani ya dakika N."""
        cutoff = time.time() - minutes * 60
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) as n FROM trades WHERE open_time >= ?",
                (cutoff,)
            ).fetchone()
        return row["n"] if row else 0

    def get_consecutive_losses(self) -> int:
        """Hesabu hasara mfululizo za mwisho."""
        try:
            with self._conn() as conn:
                rows = conn.execute("""
                    SELECT pnl_usd FROM trades
                    WHERE outcome != 'pending'
                    ORDER BY open_time DESC LIMIT 20
                """).fetchall()
        except Exception:
            return 0
        count = 0
        for r in (rows if 'rows' in dir() else []):
            if r["pnl_usd"] < 0:
                count += 1
            else:
                break
        return count


# =============================================================================
# SEHEMU 4 ║ MISTAKE CLASSIFIER
# =============================================================================

class MistakeClassifier:
    """
    Changanua biashara iliyokwisha na gundua makosa.

    Inaitwa baada ya kila biashara kufungwa.
    """

    def classify(self, rec: TradeRecord) -> Tuple[MistakeType, str, str]:
        """
        Changanua trade record na rudisha (mistake_type, notes, lesson).
        """
        if rec.outcome == TradeOutcome.PENDING:
            return MistakeType.NONE, "", ""

        is_loss    = rec.pnl_usd < 0
        is_win     = rec.pnl_usd > 0

        if not is_loss:
            # Biashara ilishinda — angalia kama kulikuwa na tatizo la bahati
            if rec.confidence < 0.58:
                notes  = (f"Signal ya chini (conf={rec.confidence:.0%}) "
                          f"ilipita filter — ilifanikiwa kwa bahati")
                lesson = "Usiamini signals za chini confidence — zinachanganya statistics"
                return MistakeType.LOW_CONFIDENCE, notes, lesson
            return MistakeType.NONE, "", ""

        # ── Angalia makosa kwa hasara ─────────────────────────────────────────

        # 1. SL too tight — SL iligonga kabla ya muda
        if (rec.max_profit_pips > 0 and
            rec.sl_pips > 0 and
            rec.max_profit_pips < rec.sl_pips * 0.5):
            notes  = (f"SL ({rec.sl_pips:.0f}p) iligonga haraka. "
                      f"Peak profit ilikuwa {rec.max_profit_pips:.0f}p tu")
            lesson = (f"Ongeza SL kwa {rec.symbol} katika {rec.session}. "
                      f"Tumia ATR × 1.5 badala ya {rec.atr_pips:.0f}p ATR")
            return MistakeType.SL_TOO_TIGHT, notes, lesson

        # 2. Against HTF bias
        if (rec.htf_bias != "NEUTRAL" and
            rec.htf_bias != "BULLISH" and rec.direction == "BUY") or \
           (rec.htf_bias != "NEUTRAL" and
            rec.htf_bias != "BEARISH" and rec.direction == "SELL"):
            opp = "BEARISH" if rec.direction == "BUY" else "BULLISH"
            if rec.htf_bias == opp:
                notes  = (f"{rec.direction} dhidi ya HTF bias ya {opp}. "
                          f"H4/D1 ilikuwa inaangazia upande mwingine")
                lesson = "Usipingane na HTF bias kamwe — inashinda karibu 70% ya wakati"
                return MistakeType.AGAINST_HTF_BIAS, notes, lesson

        # 3. Wrong session
        bad_sessions = ["OFF_PEAK", "WEEKEND", "ASIA_LATE"]
        if rec.session in bad_sessions:
            notes  = (f"Biashara ilifunguliwa wakati wa {rec.session} — "
                      f"liquidity ndogo, spread kubwa")
            lesson = f"Epuka biashara wakati wa {rec.session} kwa {rec.symbol}"
            return MistakeType.WRONG_SESSION, notes, lesson

        # 4. Low confidence ilipita
        if rec.confidence < 0.58:
            notes  = (f"Confidence {rec.confidence:.0%} ilikuwa chini ya kawaida. "
                      f"Score ilikuwa {rec.signal_score:.0f}/100")
            lesson = "Ongeza confidence threshold — 60%+ tu"
            return MistakeType.LOW_CONFIDENCE, notes, lesson

        # 5. Spread kubwa ilipuuzwa
        if _CFG:
            sym_data    = getattr(cfg, "ALL_SYMBOLS", {}).get(rec.symbol, {})
            typ_spread  = float(sym_data.get("spread_typical", 2.0))
            if rec.spread_pips > typ_spread * 2.5:
                notes  = (f"Spread ilikuwa {rec.spread_pips:.1f}p "
                          f"(typical={typ_spread:.1f}p × 2.5). "
                          f"Spread kubwa sana ilichangia hasara")
                lesson = f"Block trades za {rec.symbol} kama spread > {typ_spread*2:.1f}p"
                return MistakeType.SPREAD_IGNORED, notes, lesson

        # 6. No structure
        if not rec.last_bos and not rec.last_mss and not rec.bpr_active:
            notes  = "Hakuna BOS, MSS, wala BPR — biashara bila msingi wa structure"
            lesson = "Subiri BOS au MSS angalau moja kabla ya kuingia"
            return MistakeType.NO_STRUCTURE, notes, lesson

        # 7. False BOS
        if rec.last_bos and rec.structure_score < 10:
            notes  = (f"BOS ya {rec.last_bos} ilikuwa dhaifu (score={rec.structure_score:.0f}). "
                      f"Ilikuwa BOS ya uongo")
            lesson = "Thibitisha BOS kwa candle inayofuata kabla ya kuingia"
            return MistakeType.FALSE_BOS, notes, lesson

        # 8. Missing confluence
        if rec.signal_score < 55:
            notes  = (f"Score {rec.signal_score:.0f}/100 ilikuwa chini. "
                      f"Confluence haikutosha")
            lesson = "Hitaji angalau score 60+ na confluence factors 3+"
            return MistakeType.MISSING_CONFLUENCE, notes, lesson

        # Hasara ya kawaida — hakuna kosa maalum
        return MistakeType.NONE, "Hasara ya kawaida — strategy inafanya kazi vizuri", ""


# =============================================================================
# SEHEMU 5 ║ SL/TP OPTIMIZER
# =============================================================================

class SLTPOptimizer:
    """
    Boresha SL na TP kulingana na matokeo halisi ya biashara.

    Anatumia historia ya biashara kuhesabu:
    - ATR multiplier bora kwa SL
    - RR ratio bora kwa TP
    """

    def __init__(self, journal: TradeJournal):
        self._journal = journal

    def optimize_sl_multiplier(
        self,
        symbol  : str,
        session : str = "",
        days    : int = 60,
    ) -> Optional[float]:
        """
        Hesabu SL ATR multiplier bora kwa symbol/session.

        Angalia: kama trades nyingi zinagonga SL mapema,
        ongeza multiplier. Kama SL ni pana sana, punguza.
        """
        trades = self._journal.get_trades(
            symbol=symbol, session=session, days_back=days, limit=200
        )
        if len(trades) < MIN_TRADES_CALIBRATE:
            return None

        # Gawanya kwa makundi ya SL size
        small_sl  = [t for t in trades if t.get("sl_pips", 0) < 80]
        medium_sl = [t for t in trades if 80 <= t.get("sl_pips", 0) < 150]
        large_sl  = [t for t in trades if t.get("sl_pips", 0) >= 150]

        def _win_rate(ts):
            if not ts:
                return 0.0
            return sum(1 for t in ts if t["pnl_usd"] > 0) / len(ts)

        wr_small  = _win_rate(small_sl)
        wr_medium = _win_rate(medium_sl)
        wr_large  = _win_rate(large_sl)

        # Chagua multiplier inayolingana na SL yenye win rate bora
        if wr_large > wr_medium > wr_small and len(large_sl) >= 10:
            # SL kubwa inashinda zaidi — ongeza multiplier
            logger.info("SL Optimizer %s: large SL better (%.1f%% > %.1f%% > %.1f%%)",
                       symbol, wr_large*100, wr_medium*100, wr_small*100)
            return 2.0  # Ongeza ATR multiplier
        elif wr_small > wr_medium and len(small_sl) >= 10:
            # SL ndogo inashinda zaidi
            return 1.0
        elif len(medium_sl) >= 10:
            return 1.5
        return None

    def optimize_rr_ratio(
        self,
        symbol  : str,
        session : str = "",
        days    : int = 60,
    ) -> Optional[float]:
        """
        Hesabu RR ratio bora kwa TP.

        Angalia: TP1 inafikiwa mara ngapi? TP2? TP3?
        Kama TP1 inafikiwa asilimia kubwa, punguza TP.
        Kama bei inaendelea sana, ongeza TP.
        """
        trades = self._journal.get_trades(
            symbol=symbol, session=session, days_back=days, limit=200
        )
        if len(trades) < MIN_TRADES_CALIBRATE:
            return None

        tp1_hits = sum(1 for t in trades
                      if t.get("outcome","") in ("win_tp1","win_tp2","win_tp3"))
        tp2_hits = sum(1 for t in trades
                      if t.get("outcome","") in ("win_tp2","win_tp3"))
        total    = len(trades)

        tp1_rate = tp1_hits / total
        tp2_rate = tp2_hits / total if total > 0 else 0

        if tp1_rate >= 0.65:
            # TP1 inafikiwa mara nyingi — punguza kidogo (faida zaidi)
            return 1.8
        elif tp2_rate >= 0.40:
            # TP2 inafikiwa mara nyingi — ongeza kidogo
            return 2.5
        elif tp1_rate < 0.40:
            # TP mara nyingi haifiki — punguza zaidi
            return 1.5
        return 2.0  # Default

    def get_recommended_params(
        self, symbol: str, session: str = ""
    ) -> Dict[str, float]:
        """Pata parameters zote zilizopendekezwa."""
        sl_mult = self.optimize_sl_multiplier(symbol, session)
        rr      = self.optimize_rr_ratio(symbol, session)
        return {
            "sl_atr_multiplier" : sl_mult or 1.5,
            "tp_rr_ratio"       : rr or 2.0,
            "is_optimized"      : sl_mult is not None or rr is not None,
        }


# =============================================================================
# SEHEMU 6 ║ CONFIDENCE CALIBRATOR
# =============================================================================

class ConfidenceCalibrator:
    """
    Rekebisha confidence thresholds kwa kujifunza kutoka matokeo.

    Lengo: Pata threshold ambayo inatoa win rate ≥ 55%
    """

    def __init__(self, journal: TradeJournal):
        self._journal = journal
        self._current : Dict[str, float] = {}  # symbol → threshold

    def calibrate(
        self, symbol: str = "", days: int = 45
    ) -> Dict[str, float]:
        """
        Rekebisha confidence thresholds na rudisha adjustments.

        Returns: dict ya {symbol → new_threshold}
        """
        symbols = [symbol] if symbol else self._get_active_symbols()
        results: Dict[str, float] = {}

        for sym in symbols:
            adj = self._calibrate_symbol(sym, days)
            if adj is not None:
                results[sym] = adj

        return results

    def _calibrate_symbol(
        self, symbol: str, days: int
    ) -> Optional[float]:
        """Rekebisha threshold ya symbol moja."""
        trades = self._journal.get_trades(
            symbol=symbol, days_back=days, limit=300
        )
        if len(trades) < MIN_TRADES_CALIBRATE:
            return None

        # Gawanya kwa confidence buckets
        buckets: Dict[str, List[float]] = defaultdict(list)
        for t in trades:
            conf = float(t.get("confidence", 0))
            pnl  = float(t.get("pnl_usd", 0))
            if conf < 0.55:    key = "low"
            elif conf < 0.65:  key = "mid"
            elif conf < 0.75:  key = "high"
            else:              key = "very_high"
            buckets[key].append(pnl)

        # Hesabu win rate kwa kila bucket
        bucket_wr: Dict[str, float] = {}
        for k, pnls in buckets.items():
            if len(pnls) >= 5:
                wins = sum(1 for p in pnls if p > 0)
                bucket_wr[k] = wins / len(pnls)

        if not bucket_wr:
            return None

        # Pata bucket yenye win rate bora
        best_bucket  = max(bucket_wr, key=bucket_wr.get)
        best_wr      = bucket_wr[best_bucket]
        current_thr  = self._current.get(symbol, 0.55)

        # Rekebisha threshold
        threshold_map = {
            "low": 0.55, "mid": 0.62, "high": 0.70, "very_high": 0.78
        }
        recommended = threshold_map.get(best_bucket, 0.62)

        # Sogeza polepole (si haraka sana)
        if best_wr >= WIN_RATE_TARGET:
            new_thr = max(0.50, recommended - CONFIDENCE_STEP)
        else:
            new_thr = min(0.85, current_thr + CONFIDENCE_STEP * 2)

        if abs(new_thr - current_thr) >= CONFIDENCE_STEP:
            self._current[symbol] = new_thr
            logger.info(
                "Confidence calibrated: %s %.0f%% → %.0f%% "
                "(best bucket: %s wr=%.1f%%)",
                symbol, current_thr*100, new_thr*100,
                best_bucket, best_wr*100,
            )
            return new_thr

        return None

    def get_min_confidence(self, symbol: str) -> float:
        """Pata threshold ya sasa kwa symbol."""
        if _CFG:
            sym_data = getattr(cfg, "ALL_SYMBOLS", {}).get(symbol, {})
            default  = float(sym_data.get("confidence_min", 0.58))
        else:
            default = 0.58
        return self._current.get(symbol, default)

    def _get_active_symbols(self) -> List[str]:
        if _CFG:
            return list(getattr(cfg, "ALL_SYMBOLS", {}).keys())[:10]
        return ["XAUUSDm", "EURUSDm", "GBPUSDm", "USDJPYm", "BTCUSDm"]


# =============================================================================
# SEHEMU 7 ║ PATTERN LIBRARY
# =============================================================================

class PatternLibrary:
    """
    Hifadhi na tafuta patterns za signals.

    Pattern = fingerprint ya conditions za wakati wa kuingia.
    Inakusanya win rates kwa kila pattern na kutoa warnings.
    """

    def __init__(self, journal: TradeJournal):
        self._journal = journal
        self._cache   : Dict[str, Dict] = {}
        self._cache_ts: float = 0.0

    def lookup(self, pattern_hash: str) -> Dict[str, Any]:
        """Tafuta pattern na rudisha stats zake."""
        if time.time() - self._cache_ts > 300 or pattern_hash not in self._cache:
            try:
                stats = self._journal.get_pattern_stats(pattern_hash)
            except Exception:
                return {"known": False, "total": 0}
            if stats:
                self._cache[pattern_hash] = stats
                self._cache_ts = time.time()
            else:
                return {"known": False, "total": 0}

        stats = self._cache.get(pattern_hash, {})
        if not stats or stats.get("total", 0) < PATTERN_MIN_MATCHES:
            return {"known": False, "total": stats.get("total", 0)}

        return {
            "known"      : True,
            "total"      : stats["total"],
            "win_rate"   : stats["win_rate"],
            "avg_pnl"    : stats["avg_pnl"],
            "profitable" : stats["profitable"],
            "warning"    : stats["win_rate"] < 0.40,
        }

    def is_dangerous_pattern(self, pattern_hash: str) -> Tuple[bool, str]:
        """Angalia kama pattern hii ni hatari."""
        stats = self.lookup(pattern_hash)
        if not stats.get("known"):
            return False, ""
        if stats.get("win_rate", 1.0) < 0.35:
            return (
                True,
                f"Pattern hii ina win rate {stats['win_rate']:.0%} "
                f"kwa trades {stats['total']} — HATARI!"
            )
        return False, ""

    def is_high_probability(self, pattern_hash: str) -> Tuple[bool, str]:
        """Angalia kama pattern hii ina uwezekano mkubwa."""
        stats = self.lookup(pattern_hash)
        if not stats.get("known"):
            return False, ""
        if stats.get("win_rate", 0) >= 0.70 and stats.get("total", 0) >= 10:
            return (
                True,
                f"Pattern bora! Win rate {stats['win_rate']:.0%} "
                f"kwa trades {stats['total']} 🔥"
            )
        return False, ""


# =============================================================================
# SEHEMU 8 ║ DANGER DETECTOR
# =============================================================================

class DangerDetector:
    """
    Gundua hali hatari kabla ya kuingia biashara.

    Hii ni "guardian angel" — inaangalia nyakati ambazo AI inaweza kukosea.
    """

    def __init__(self, journal: TradeJournal):
        self._journal = journal

    def analyze(self, signal: Dict[str, Any]) -> List[DangerSignal]:
        """
        Angalia signal na rudisha orodha ya hatari zilizogundulika.
        """
        dangers: List[DangerSignal] = []
        symbol  = signal.get("symbol", "")
        session = signal.get("session", "")
        conf    = float(signal.get("confidence", 0.65))
        score   = float(signal.get("score", 55.0))
        spread  = float(signal.get("spread_pips", 0.0))

        # 1. Consecutive losses
        consec = self._journal.get_consecutive_losses()
        if consec >= 4:
            dangers.append(DangerSignal(
                level       = DangerLevel.HIGH,
                type        = "CONSECUTIVE_LOSSES",
                description = f"Hasara {consec} mfululizo — epuka biashara sasa",
                value       = consec,
                recommendation = "Pumzika masaa 2 na tathmini strategy",
                auto_block  = consec >= 5,
            ))

        # 2. Overtrading — biashara nyingi sana haraka
        recent = self._journal.get_recent_trades_count(minutes=60)
        if recent >= 6:
            dangers.append(DangerSignal(
                level       = DangerLevel.MEDIUM,
                type        = "OVERTRADING",
                description = f"Biashara {recent} katika saa moja — nyingi sana",
                value       = recent,
                recommendation = "Subiri dakika 30 kabla ya biashara nyingine",
                auto_block  = recent >= 8,
            ))

        # 3. Session hatari
        if session in ("OFF_PEAK", "WEEKEND"):
            dangers.append(DangerSignal(
                level       = DangerLevel.HIGH,
                type        = "BAD_SESSION",
                description = f"Session ya {session} — liquidity ndogo",
                value       = 0,
                recommendation = "Subiri London au NY session",
                auto_block  = True,
            ))

        # 4. Spread kubwa
        if spread > 0 and _CFG:
            sym_data   = getattr(cfg, "ALL_SYMBOLS", {}).get(symbol, {})
            typ_spread = float(sym_data.get("spread_typical", 2.0))
            max_spread = float(sym_data.get("spread_max", 10.0))
            if spread > max_spread:
                dangers.append(DangerSignal(
                    level       = DangerLevel.CRITICAL,
                    type        = "SPREAD_SPIKE",
                    description = (f"Spread {spread:.1f}p > max {max_spread:.1f}p "
                                  f"({spread/typ_spread:.1f}× typical)"),
                    value       = spread,
                    recommendation = "Subiri spread irudi kawaida",
                    auto_block  = True,
                ))
            elif spread > typ_spread * 2.5:
                dangers.append(DangerSignal(
                    level       = DangerLevel.MEDIUM,
                    type        = "HIGH_SPREAD",
                    description = f"Spread {spread:.1f}p = {spread/typ_spread:.1f}× typical",
                    value       = spread,
                    recommendation = "Punguza lot au subiri",
                    auto_block  = False,
                ))

        # 5. Low confidence
        if conf < 0.55:
            dangers.append(DangerSignal(
                level       = DangerLevel.HIGH,
                type        = "LOW_CONFIDENCE",
                description = f"Confidence {conf:.0%} ni chini sana",
                value       = conf,
                recommendation = "Subiri signal yenye confidence ≥ 60%",
                auto_block  = conf < 0.50,
            ))

        # 6. Historical performance warning kwa symbol hii katika session hii
        stats = self._journal.get_stats(symbol=symbol, session=session, days_back=30)
        if stats.get("total", 0) >= 10 and stats.get("win_rate", 1.0) < 0.35:
            dangers.append(DangerSignal(
                level       = DangerLevel.HIGH,
                type        = "POOR_HISTORICAL",
                description = (f"{symbol} katika {session} ina win rate "
                              f"{stats['win_rate']:.0%} (trades {stats['total']})"),
                value       = stats["win_rate"],
                recommendation = f"Epuka {symbol} katika {session} — imekuwa mbaya",
                auto_block  = stats["win_rate"] < 0.25,
            ))

        # 7. ATR mabadiliko makubwa (volatility spike)
        context = signal.get("context", {})
        atr     = float(context.get("atr", signal.get("atr", 0)))
        if atr > 0 and _CFG:
            sym_data    = getattr(cfg, "ALL_SYMBOLS", {}).get(symbol, {})
            atr_typical = float(sym_data.get("atr_typical", 100))
            pip_size    = float(sym_data.get("pip_size", 0.0001))
            atr_pips    = atr / pip_size if pip_size > 0 else 0
            if atr_pips > atr_typical * 3:
                dangers.append(DangerSignal(
                    level       = DangerLevel.HIGH,
                    type        = "VOLATILITY_SPIKE",
                    description = (f"ATR {atr_pips:.0f}p = "
                                  f"{atr_pips/atr_typical:.1f}× typical — "
                                  f"volatility kubwa sana"),
                    value       = atr_pips,
                    recommendation = "Punguza lot size kwa 50% au subiri",
                    auto_block  = atr_pips > atr_typical * 5,
                ))

        return dangers

    def is_safe_to_trade(
        self, signal: Dict[str, Any]
    ) -> Tuple[bool, DangerLevel, str]:
        """
        Angalia kama biashara iko salama.

        Returns: (safe, max_danger_level, reason)
        """
        dangers = self.analyze(signal)
        if not dangers:
            return True, DangerLevel.SAFE, ""

        # Angalia kama kuna danger inayozuia
        blockers = [d for d in dangers if d.auto_block]
        if blockers:
            worst = max(blockers, key=lambda d: d.level.value)
            return False, worst.level, worst.description

        # Angalia max danger level
        max_danger = max(dangers, key=lambda d: d.level.value)
        return True, max_danger.level, max_danger.description


# =============================================================================
# SEHEMU 9 ║ BROKER PROFILER
# =============================================================================

class BrokerProfiler:
    """
    Jifunza tabia ya broker — spread, slippage, execution quality.

    Inakusanya data na kutoa adjustments kwa signal engine.
    """

    def __init__(self, journal: TradeJournal):
        self._journal = journal
        self._cache: Dict[str, Dict] = {}

    def record_execution(
        self,
        account_id  : str,
        symbol      : str,
        spread_pips : float,
        slippage_pips: float = 0.0,
        exec_ms     : float = 0.0,
        session     : str   = "",
    ) -> None:
        """Hifadhi data ya execution moja."""
        self._journal.save_broker_stat(
            account_id, symbol, spread_pips, slippage_pips, exec_ms, session
        )

    def get_typical_spread(
        self, account_id: str, symbol: str, session: str = ""
    ) -> float:
        """Pata spread ya kawaida ya broker kwa symbol/session."""
        cache_key = f"{account_id}_{symbol}_{session}"
        if cache_key in self._cache:
            return self._cache[cache_key].get("spread", 2.0)

        with self._journal._conn() as conn:
            where  = "account_id=? AND symbol=?"
            params = [account_id, symbol]
            if session:
                where  += " AND session=?"
                params.append(session)
            row = conn.execute(
                f"SELECT AVG(spread_pips) as avg_spread, "
                f"COUNT(*) as n FROM broker_stats "
                f"WHERE {where} ORDER BY timestamp DESC LIMIT 100",
                params
            ).fetchone()

        if row and row["n"] >= 5:
            result = {"spread": round(float(row["avg_spread"]), 2), "n": row["n"]}
            self._cache[cache_key] = result
            return result["spread"]

        # Fallback kwa CONFIG
        if _CFG:
            sym_data = getattr(cfg, "ALL_SYMBOLS", {}).get(symbol, {})
            return float(sym_data.get("spread_typical", 2.0))
        return 2.0

    def get_avg_slippage(self, account_id: str, symbol: str) -> float:
        """Pata slippage ya kawaida."""
        with self._journal._conn() as conn:
            row = conn.execute(
                "SELECT AVG(slippage_pips) as avg_slip FROM broker_stats "
                "WHERE account_id=? AND symbol=? "
                "ORDER BY timestamp DESC LIMIT 50",
                (account_id, symbol)
            ).fetchone()
        return round(float(row["avg_slip"]), 2) if row and row["avg_slip"] else 0.5

    def get_worst_spread_sessions(self, account_id: str, symbol: str) -> List[str]:
        """Pata sessions ambapo spread ni kubwa zaidi."""
        with self._journal._conn() as conn:
            rows = conn.execute("""
                SELECT session, AVG(spread_pips) as avg_sp
                FROM broker_stats
                WHERE account_id=? AND symbol=? AND session!=''
                GROUP BY session
                ORDER BY avg_sp DESC LIMIT 3
            """, (account_id, symbol)).fetchall()
        return [r["session"] for r in rows if r["avg_sp"] > 3.0]


# =============================================================================
# SEHEMU 10 ║ ADAPTOR ENGINE — MKURUGENZI MKUU
# =============================================================================

class AdaptorEngine:
    """
    ╔═══════════════════════════════════════════════════════════╗
    ║  🧠 AdaptorEngine — Ubongo wa Kujifunza na Kujiboresha   ║
    ╚═══════════════════════════════════════════════════════════╝

    Anaunganisha components zote na kutoa:
    - LearningAdjustments (kwa SIGNAL_ENGINE)
    - DangerSignals (kwa TRADE_EXECUTOR)
    - Self-calibration (kila biashara 50)
    - Daily learning report

    MATUMIZI:
        adaptor = AdaptorEngine()

        # Hifadhi trade mpya baada ya kufunguliwa
        adaptor.on_trade_opened(signal_dict, execution_record)

        # Hifadhi matokeo baada ya kufungwa
        adaptor.on_trade_closed(position, close_reason)

        # Pata adjustments za sasa (kwa signal engine)
        adj = adaptor.get_adjustments()
        adjusted_signal = adj.apply_to_signal(signal_dict)

        # Angalia kama biashara iko salama
        safe, level, reason = adaptor.is_safe_to_enter(signal_dict)
    """

    def __init__(
        self,
        db_path         : str   = "learning.db",
        calibrate_every : int   = CALIBRATE_EVERY,
        on_calibration  : Optional[Callable[[CalibrationResult], None]] = None,
        on_danger       : Optional[Callable[[DangerSignal], None]] = None,
    ):
        # DB path kutoka CONFIG kama inapatikana
        if _CFG:
            db_path = getattr(cfg, "LEARNING_DB_FILE", db_path)

        self._db_path       = db_path
        self._cal_every     = calibrate_every
        self._on_cal        = on_calibration
        self._on_danger     = on_danger

        # Components
        self._journal       = TradeJournal(db_path)
        self._classifier    = MistakeClassifier()
        self._sltp_opt      = SLTPOptimizer(self._journal)
        self._conf_cal      = ConfidenceCalibrator(self._journal)
        self._patterns      = PatternLibrary(self._journal)
        self._danger        = DangerDetector(self._journal)
        self._broker        = BrokerProfiler(self._journal)

        # State
        self._adjustments   = LearningAdjustments()
        self._trades_since_cal: int = 0
        self._lock          = threading.RLock()

        # Mapping: signal_id → trade_id
        self._signal_to_trade: Dict[str, str] = {}

        # Stats
        self._stats = {
            "total_recorded" : 0,
            "calibrations"   : 0,
            "dangers_found"  : 0,
            "blocked_trades" : 0,
            "start_time"     : time.time(),
        }

        # Load adjustments kutoka DB
        self._load_adjustments()

        logger.info("AdaptorEngine imeanza ✅ (db=%s cal_every=%d)",
                    db_path, calibrate_every)

    # ─────────────────────────────────────────────────────────────────────────
    # TRADE LIFECYCLE
    # ─────────────────────────────────────────────────────────────────────────

    def on_trade_opened(
        self,
        signal      : Dict[str, Any],
        execution   : Any = None,  # ExecutionRecord
        spread_pips : float = 0.0,
    ) -> str:
        """
        Inaitwa baada ya biashara kufunguliwa.

        Returns: trade_id (tumia hii baadaye kwa on_trade_closed)
        """
        import uuid as _uuid
        trade_id   = str(_uuid.uuid4())[:16]
        signal_id  = signal.get("signal_id",
                      getattr(execution, "signal_id", "") if execution else "")

        # Pata taarifa za execution
        ticket     = int(getattr(execution, "ticket", signal.get("ticket", 0)))
        account_id = str(getattr(execution, "account_id", signal.get("account_id","")))
        fill_price = float(getattr(execution, "fill_price", signal.get("entry_price", 0.0)))
        lot        = float(getattr(execution, "lot", signal.get("lot", 0.01)))

        # Pata taarifa za indicators
        ind     = signal.get("indicators", {}) or {}
        struct  = signal.get("structure", {}) or {}
        ctx     = signal.get("context", {}) or {}

        pip_size = 0.0001
        if _CFG:
            pip_size = float(
                getattr(cfg, "ALL_SYMBOLS", {})
                .get(signal.get("symbol",""), {})
                .get("pip_size", 0.0001)
            )

        entry  = float(signal.get("entry_price", fill_price))
        sl     = float(signal.get("sl", 0.0))
        tp1    = float(signal.get("tp1", 0.0))

        sl_pips = abs(entry - sl) / pip_size if (pip_size > 0 and sl > 0) else 0
        tp1_pips= abs(tp1 - entry) / pip_size if (pip_size > 0 and tp1 > 0) else 0
        rr      = round(tp1_pips / sl_pips, 2) if sl_pips > 0 else 0.0

        # Jenga TradeRecord
        rec = TradeRecord(
            trade_id      = trade_id,
            signal_id     = signal_id,
            ticket        = ticket,
            account_id    = account_id,
            symbol        = signal.get("symbol", ""),
            direction     = signal.get("direction", signal.get("signal_type", "")),
            timeframe     = signal.get("timeframe", "H1"),
            mode          = signal.get("mode", "INTRADAY"),
            session       = signal.get("session", ""),
            is_kill_zone  = bool(signal.get("is_kill_zone", False)),
            kill_zone_name= signal.get("kill_zone_name", ""),
            entry_price   = entry,
            fill_price    = fill_price,
            sl            = sl,
            tp1           = tp1,
            tp2           = float(signal.get("tp2", 0.0)),
            tp3           = float(signal.get("tp3", 0.0)),
            lot           = lot,
            sl_pips       = round(sl_pips, 1),
            tp1_pips      = round(tp1_pips, 1),
            rr_ratio      = rr,
            confidence    = float(signal.get("confidence", 0.65)),
            signal_score  = float(signal.get("score", signal.get("signal_score", 55.0))),
            htf_bias      = signal.get("htf_bias", "NEUTRAL"),
            signal_types  = json.dumps(signal.get("signal_types",
                                       signal.get("reasons", []))),
            # Indicators
            atr           = float(ind.get("atr", ctx.get("atr", 0))),
            atr_pips      = float(ind.get("atr_pips", 0)),
            rsi_14        = float(ind.get("rsi_14", 50)),
            macd_hist     = float(ind.get("macd_histogram", 0)),
            adx           = float(ind.get("adx", 0)),
            ema_trend     = str(ind.get("ema_trend", "NEUTRAL")),
            vwap_position = str(ind.get("vwap_position", "NEUTRAL")),
            spread_pips   = spread_pips or float(signal.get("spread_pips", 0)),
            market_regime = str(ind.get("market_regime", "unknown")),
            volatility    = str(ind.get("volatility", "normal")),
            # Structure
            last_bos      = str(struct.get("last_bos", "") or ""),
            last_mss      = str(struct.get("last_mss", "") or ""),
            price_zone    = str(struct.get("price_zone", "NEUTRAL")),
            in_ote        = bool(struct.get("in_ote", False)),
            bpr_active    = bool(struct.get("bpr_active", False)),
            dmr           = float(struct.get("dmr", 0)),
            structure_score= float(struct.get("structure_score", 0)),
            structure_bias= str(struct.get("structure_bias", "NEUTRAL")),
            open_time     = time.time(),
        )

        # Hesabu pattern hash
        rec.pattern_hash = rec.compute_pattern_hash()

        # Hifadhi
        self._journal.save_trade(rec)

        with self._lock:
            self._signal_to_trade[signal_id] = trade_id
            self._stats["total_recorded"] += 1

        # Hifadhi broker stats
        if account_id and rec.symbol and spread_pips > 0:
            self._broker.record_execution(
                account_id, rec.symbol, spread_pips, 0.0, 0.0, rec.session
            )

        logger.info(
            "📚 Trade recorded: %s %s %s lot=%.3f "
            "sl=%.0fp tp=%.0fp rr=%.1f conf=%.0f%%",
            trade_id, rec.direction, rec.symbol, rec.lot,
            rec.sl_pips, rec.tp1_pips, rec.rr_ratio, rec.confidence*100,
        )

        return trade_id

    def on_trade_closed(
        self,
        trade_id    : str,
        pnl_usd     : float,
        pnl_pips    : float,
        close_reason: str,
        hold_hours  : float = 0.0,
        max_profit_pips: float = 0.0,
        max_loss_pips  : float = 0.0,
        slippage_pips  : float = 0.0,
        fill_price     : float = 0.0,
    ) -> Optional[TradeRecord]:
        """
        Inaitwa baada ya biashara kufungwa.

        1. Gundua outcome
        2. Classify mistake
        3. Sasisha database
        4. Trigger calibration kama inahitajika
        """
        # Pata record
        trades = self._journal.get_trades(limit=1)
        # Kwa simplicity, tambua outcome kutoka pnl
        if pnl_usd > 0:
            if "tp3" in close_reason.lower():
                outcome = TradeOutcome.WIN_TP3
            elif "tp2" in close_reason.lower():
                outcome = TradeOutcome.WIN_TP2
            elif "trail" in close_reason.lower():
                outcome = TradeOutcome.WIN_TRAILING
            else:
                outcome = TradeOutcome.WIN_TP1
        elif pnl_usd == 0:
            outcome = TradeOutcome.BREAKEVEN
        else:
            if "sl" in close_reason.lower():
                outcome = TradeOutcome.LOSS_SL
            elif "time" in close_reason.lower():
                outcome = TradeOutcome.LOSS_TIME
            else:
                outcome = TradeOutcome.LOSS_MANUAL

        # Classify mistake (kwa hasara)
        mistake = MistakeType.NONE
        notes   = ""
        lesson  = ""
        if pnl_usd < 0:
            # Tengeneza partial record kwa classifier
            tmp_rec = TradeRecord(
                pnl_usd         = pnl_usd,
                outcome         = outcome,
                max_profit_pips = max_profit_pips,
            )
            # Pata data ya msingi kutoka DB
            with self._journal._conn() as conn:
                row = conn.execute(
                    "SELECT * FROM trades WHERE trade_id=?", (trade_id,)
                ).fetchone()
            if row:
                d = dict(row)
                for k in ["sl_pips","atr_pips","confidence","signal_score",
                          "session","htf_bias","last_bos","last_mss",
                          "structure_score","bpr_active","symbol",
                          "spread_pips","rsi_14","adx","direction"]:
                    if hasattr(tmp_rec, k) and k in d:
                        setattr(tmp_rec, k, d[k])
            mistake, notes, lesson = self._classifier.classify(tmp_rec)

        # Sasisha database
        self._journal.update_outcome(
            trade_id         = trade_id,
            outcome          = outcome,
            pnl_usd          = pnl_usd,
            pnl_pips         = pnl_pips,
            close_reason     = close_reason,
            close_time       = time.time(),
            hold_hours       = hold_hours,
            mistake_type     = mistake,
            mistake_notes    = notes,
            max_profit_pips  = max_profit_pips,
            max_loss_pips    = max_loss_pips,
            slippage_pips    = slippage_pips,
            lesson           = lesson,
        )

        icon = "✅" if pnl_usd >= 0 else "❌"
        logger.info(
            "%s Trade closed: %s | pnl=%.2f$ (%.1fp) | "
            "reason=%s | mistake=%s",
            icon, trade_id, pnl_usd, pnl_pips,
            close_reason, mistake.value,
        )

        # Log lesson
        if lesson:
            logger.info("💡 Somo: %s", lesson)

        # Trigger calibration
        with self._lock:
            self._trades_since_cal += 1
            if self._trades_since_cal >= self._cal_every:
                self._trades_since_cal = 0
                threading.Thread(
                    target=self._run_calibration,
                    daemon=True
                ).start()

        return None

    def on_trade_closed_from_position(
        self, position: Any, reason: Any
    ) -> None:
        """
        Overload — inaitwa na EA_CONNECTOR na LivePosition object.
        """
        # Tafuta trade_id kutoka signal_id
        signal_id = getattr(position, "signal_id", "")
        trade_id  = self._signal_to_trade.get(signal_id, "")

        if not trade_id:
            logger.debug("Trade ID haikupatikana kwa signal %s", signal_id)
            return

        reason_str = reason.value if hasattr(reason, "value") else str(reason)
        pnl_usd    = float(getattr(position, "pnl_usd",    0.0))
        pnl_pips   = float(getattr(position, "pnl_pips",   0.0))
        hold_h     = float(getattr(position, "hold_time_hours", 0.0))
        max_p      = float(getattr(position, "max_profit_pips", 0.0))
        max_l      = float(getattr(position, "max_drawdown_pips", 0.0))

        self.on_trade_closed(
            trade_id        = trade_id,
            pnl_usd         = pnl_usd,
            pnl_pips        = pnl_pips,
            close_reason    = reason_str,
            hold_hours      = hold_h,
            max_profit_pips = max_p,
            max_loss_pips   = max_l,
        )

    # ─────────────────────────────────────────────────────────────────────────
    # SIGNAL EVALUATION
    # ─────────────────────────────────────────────────────────────────────────

    def evaluate_signal(
        self, signal: Dict[str, Any]
    ) -> Tuple[bool, DangerLevel, str, Dict[str, Any]]:
        """
        Tathmini signal kabla ya execution.

        Returns:
            (safe: bool, danger_level, reason, enriched_signal)
        """
        # 1. Danger check
        safe, level, reason = self._danger.is_safe_to_trade(signal)
        if not safe:
            self._stats["blocked_trades"] += 1
            logger.warning("🚫 Signal blocked: %s — %s", level.value, reason)
            return False, level, reason, signal

        # 2. Pattern check
        tmp_rec = TradeRecord(
            symbol      = signal.get("symbol", ""),
            direction   = signal.get("direction", "BUY"),
            session     = signal.get("session", ""),
            timeframe   = signal.get("timeframe", "H1"),
            ema_trend   = signal.get("indicators", {}).get("ema_trend", "NEUTRAL"),
            htf_bias    = signal.get("htf_bias", "NEUTRAL"),
            vwap_position= signal.get("indicators", {}).get("vwap_position","NEUTRAL"),
            price_zone  = signal.get("structure", {}).get("price_zone","NEUTRAL"),
            last_bos    = signal.get("structure", {}).get("last_bos","") or "",
            last_mss    = signal.get("structure", {}).get("last_mss","") or "",
            in_ote      = bool(signal.get("structure", {}).get("in_ote", False)),
            bpr_active  = bool(signal.get("structure", {}).get("bpr_active", False)),
            rsi_14      = float(signal.get("indicators", {}).get("rsi_14", 50)),
            adx         = float(signal.get("indicators", {}).get("adx", 0)),
        )
        ph = tmp_rec.compute_pattern_hash()

        is_dangerous, d_reason = self._patterns.is_dangerous_pattern(ph)
        if is_dangerous:
            logger.warning("⚠️ Dangerous pattern: %s — %s", ph, d_reason)
            signal["_pattern_warning"] = d_reason

        is_high_prob, hp_reason = self._patterns.is_high_probability(ph)
        if is_high_prob:
            logger.info("🔥 High probability pattern: %s — %s", ph, hp_reason)
            signal["_pattern_bonus"] = hp_reason

        # 3. Apply adjustments
        enriched = self._adjustments.apply_to_signal(signal)
        enriched["_pattern_hash"] = ph

        # 4. Check minimum confidence after adjustment
        min_conf = self._conf_cal.get_min_confidence(signal.get("symbol",""))
        if float(enriched.get("confidence", 0)) < min_conf:
            self._stats["blocked_trades"] += 1
            reason = (f"Confidence {enriched.get('confidence',0):.0%} "
                     f"< calibrated minimum {min_conf:.0%} "
                     f"kwa {signal.get('symbol','')}")
            return False, DangerLevel.MEDIUM, reason, enriched

        return True, level, reason, enriched

    def is_safe_to_enter(
        self, signal: Dict[str, Any]
    ) -> Tuple[bool, DangerLevel, str]:
        """Shorthand — angalia tu kama iko salama."""
        safe, level, reason, _ = self.evaluate_signal(signal)
        return safe, level, reason

    # ─────────────────────────────────────────────────────────────────────────
    # ADJUSTMENTS
    # ─────────────────────────────────────────────────────────────────────────

    def get_adjustments(self) -> LearningAdjustments:
        """Pata adjustments za sasa."""
        with self._lock:
            return self._adjustments

    def _run_calibration(self) -> None:
        """Fanya calibration — inafanya kazi kwenye thread yake."""
        logger.info("🔄 Calibration inaanza...")
        try:
            result = self._calibrate()
            self._stats["calibrations"] += 1

            # Hifadhi kwenye DB
            with self._journal._conn() as conn:
                conn.execute("""
                    INSERT INTO calibrations
                    (timestamp, trades_analyzed, win_rate, avg_pnl,
                     profit_factor, adjustments, summary)
                    VALUES (?,?,?,?,?,?,?)
                """, (
                    result.timestamp, result.trades_analyzed,
                    result.win_rate, result.avg_pnl, result.profit_factor,
                    json.dumps(result.confidence_adjustments),
                    result.summary_text,
                ))

            if self._on_cal:
                try:
                    self._on_cal(result)
                except Exception:
                    pass

            logger.info(
                "✅ Calibration imekamilika: trades=%d win=%.1f%% pf=%.2f | %s",
                result.trades_analyzed, result.win_rate*100,
                result.profit_factor, result.summary_text,
            )
        except Exception as e:
            logger.error("Calibration error: %s", e)

    def _calibrate(self) -> CalibrationResult:
        """Fanya calibration na sasisha adjustments."""
        result = CalibrationResult()

        # Global stats (siku 30)
        stats   = self._journal.get_stats(days_back=30)
        result.trades_analyzed = stats.get("total", 0)
        result.win_rate        = stats.get("win_rate", 0.5)
        result.avg_pnl         = stats.get("avg_pnl", 0.0)
        result.profit_factor   = stats.get("profit_factor", 1.0)

        if result.trades_analyzed < MIN_TRADES_CALIBRATE:
            result.summary_text = (
                f"Trades {result.trades_analyzed} < {MIN_TRADES_CALIBRATE} "
                f"zinazohitajika — calibration imepigwa kura"
            )
            return result

        new_adj = LearningAdjustments()

        # 1. Confidence calibration
        conf_adj = self._conf_cal.calibrate(days=30)
        for sym, thr in conf_adj.items():
            new_adj.min_confidence[sym] = thr
        result.confidence_adjustments = conf_adj

        # 2. SL/TP optimization kwa symbols kuu
        active_syms = self._get_active_symbols_from_db()
        for sym in active_syms:
            params = self._sltp_opt.get_recommended_params(sym)
            if params["is_optimized"]:
                new_adj.sl_atr_mult[sym] = params["sl_atr_multiplier"]
                new_adj.tp_rr_ratio[sym] = params["tp_rr_ratio"]
                result.sl_multiplier_adjustments[sym] = params["sl_atr_multiplier"]
                result.tp_rr_adjustments[sym]         = params["tp_rr_ratio"]

        # 3. Symbol lot multipliers kulingana na performance
        for sym in active_syms:
            sym_stats = self._journal.get_stats(symbol=sym, days_back=30)
            if sym_stats.get("total", 0) >= 10:
                wr = sym_stats.get("win_rate", 0.5)
                if wr >= 0.65:
                    new_adj.lot_multipliers[sym] = 1.10   # Ongeza 10%
                elif wr <= 0.35:
                    new_adj.lot_multipliers[sym] = 0.75   # Punguza 25%
                else:
                    new_adj.lot_multipliers[sym] = 1.0

        # 4. Session filters
        mistake_breakdown = self._journal.get_mistake_breakdown(days_back=30)
        if mistake_breakdown.get("wrong_session", 0) >= 3:
            result.session_filters_updated.append("OFF_PEAK blocked")

        # 5. Global confidence adjustment
        if result.win_rate < 0.40:
            new_adj.global_confidence_adj = 0.05   # Ongeza threshold kwa 5%
        elif result.win_rate >= 0.65:
            new_adj.global_confidence_adj = -0.02  # Punguza kidogo

        # 6. Consecutive losses cooldown
        consec = self._journal.get_consecutive_losses()
        if consec >= 4:
            new_adj.cooldown_active = True
            new_adj.cooldown_reason = f"Hasara {consec} mfululizo"
        else:
            new_adj.cooldown_active = False

        # Tumia adjustments
        with self._lock:
            self._adjustments = new_adj
            self._save_adjustments(new_adj)

        # Tengeneza summary
        changes = []
        if conf_adj:
            changes.append(f"confidence: {len(conf_adj)} symbols")
        if result.sl_multiplier_adjustments:
            changes.append(f"SL: {len(result.sl_multiplier_adjustments)} symbols")
        if new_adj.cooldown_active:
            changes.append(f"⚠️ COOLDOWN: {new_adj.cooldown_reason}")

        result.summary_text = (
            f"WR={result.win_rate:.0%} PF={result.profit_factor:.2f} "
            f"| " + (", ".join(changes) if changes else "Hakuna mabadiliko makubwa")
        )
        return result

    def _save_adjustments(self, adj: LearningAdjustments) -> None:
        """Hifadhi adjustments kwenye DB."""
        try:
            with self._journal._conn() as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO meta VALUES ('adjustments', ?)",
                    (json.dumps(adj.to_dict()),)
                )
        except Exception as e:
            logger.debug("Save adjustments error: %s", e)

    def _load_adjustments(self) -> None:
        """Pakia adjustments zilizohifadhiwa."""
        try:
            with self._journal._conn() as conn:
                row = conn.execute(
                    "SELECT value FROM meta WHERE key='adjustments'"
                ).fetchone()
            if row and row["value"]:
                d = json.loads(row["value"])
                adj = LearningAdjustments(
                    min_confidence  = d.get("min_confidence", {}),
                    sl_atr_mult     = d.get("sl_atr_mult", {}),
                    tp_rr_ratio     = d.get("tp_rr_ratio", {}),
                    lot_multipliers = d.get("lot_multipliers", {}),
                    avoid_sessions  = d.get("avoid_sessions", {}),
                    symbol_confidence= d.get("symbol_confidence", {}),
                    global_confidence_adj= d.get("global_confidence_adj", 0.0),
                    cooldown_active = d.get("cooldown_active", False),
                    cooldown_reason = d.get("cooldown_reason", ""),
                )
                with self._lock:
                    self._adjustments = adj
                logger.info("Adjustments zimepakiwa kutoka DB")
        except Exception as e:
            logger.debug("Load adjustments error: %s", e)

    def _get_active_symbols_from_db(self) -> List[str]:
        """Pata symbols ambazo zina biashara za hivi karibuni."""
        with self._journal._conn() as conn:
            rows = conn.execute("""
                SELECT DISTINCT symbol FROM trades
                WHERE open_time >= ? AND outcome != 'pending'
                ORDER BY open_time DESC LIMIT 50
            """, (time.time() - 30*86400,)).fetchall()
        return [r["symbol"] for r in rows]

    # ─────────────────────────────────────────────────────────────────────────
    # REPORTING
    # ─────────────────────────────────────────────────────────────────────────

    def get_daily_report(self, days_back: int = 1) -> Dict[str, Any]:
        """Tengeneza ripoti ya kila siku."""
        stats    = self._journal.get_stats(days_back=days_back)
        mistakes = self._journal.get_mistake_breakdown(days_back=days_back)
        adj      = self.get_adjustments()

        report = {
            "date"              : datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "performance"       : stats,
            "mistakes"          : mistakes,
            "cooldown_active"   : adj.cooldown_active,
            "adjustments_active": bool(adj.min_confidence or adj.sl_atr_mult),
            "top_lessons"       : self._get_top_lessons(days_back),
            "best_session"      : self._journal.get_best_session(),
        }
        return report

    def _get_top_lessons(self, days_back: int = 7) -> List[str]:
        """Pata masomo muhimu ya hivi karibuni."""
        cutoff = time.time() - days_back * 86400
        with self._journal._conn() as conn:
            rows = conn.execute("""
                SELECT lesson, COUNT(*) as n FROM trades
                WHERE open_time >= ? AND lesson != '' AND lesson IS NOT NULL
                GROUP BY lesson ORDER BY n DESC LIMIT 5
            """, (cutoff,)).fetchall()
        return [r["lesson"] for r in rows]

    def print_learning_report(self) -> None:
        """Chapisha ripoti kamili ya kujifunza."""
        report = self.get_daily_report(days_back=7)
        perf   = report["performance"]
        adj    = self.get_adjustments()

        print("\n" + "═"*64)
        print("  🧠 NANOBOT AI — ADAPTOR LEARNING REPORT")
        print("═"*64)
        print(f"  Trades leo   : {perf.get('total',0)}")
        print(f"  Win Rate     : {perf.get('win_rate',0):.1%}")
        print(f"  Avg P/L      : ${perf.get('avg_pnl',0):.2f}")
        print(f"  Profit Factor: {perf.get('profit_factor',0):.2f}")

        if report["mistakes"]:
            print(f"\n  ── Makosa Yaliyotokea ──")
            for mtype, cnt in sorted(report["mistakes"].items(),
                                      key=lambda x: -x[1]):
                print(f"    {mtype:25s}: {cnt}×")

        if report["top_lessons"]:
            print(f"\n  ── Masomo ──")
            for lesson in report["top_lessons"][:3]:
                print(f"    💡 {lesson}")

        if adj.cooldown_active:
            print(f"\n  ⚠️  COOLDOWN: {adj.cooldown_reason}")

        if adj.min_confidence:
            print(f"\n  ── Confidence Thresholds ──")
            for sym, thr in list(adj.min_confidence.items())[:5]:
                print(f"    {sym:25s}: ≥{thr:.0%}")

        if adj.lot_multipliers:
            print(f"\n  ── Lot Multipliers ──")
            for sym, mult in list(adj.lot_multipliers.items())[:5]:
                icon = "📈" if mult > 1 else "📉"
                print(f"    {sym:25s}: {icon} {mult:.2f}×")

        print(f"\n  Calibrations   : {self._stats['calibrations']}")
        print(f"  Blocked trades : {self._stats['blocked_trades']}")
        print(f"  Best session   : {report['best_session'] or 'N/A'}")
        print("═"*64 + "\n")

    def get_stats(self) -> Dict[str, Any]:
        uptime = time.time() - self._stats.get("start_time", time.time())
        return {
            **self._stats,
            "uptime_sec"    : round(uptime, 1),
            "db_path"       : self._db_path,
            "adjustments"   : self._adjustments.to_dict(),
        }


# =============================================================================
# SEHEMU 11 ║ GLOBAL INSTANCE
# =============================================================================

_adaptor: Optional[AdaptorEngine] = None


def get_adaptor() -> Optional[AdaptorEngine]:
    """Pata global AdaptorEngine instance."""
    return _adaptor


def init_adaptor(
    db_path         : str  = "learning.db",
    calibrate_every : int  = CALIBRATE_EVERY,
    on_calibration  : Optional[Callable] = None,
    on_danger       : Optional[Callable] = None,
    **kwargs,
) -> AdaptorEngine:
    """
    Unda na anza global AdaptorEngine.

    MATUMIZI KUTOKA TRADE_EXECUTOR:

        from ADAPTOR import init_adaptor, get_adaptor

        adaptor = init_adaptor()

        # Baada ya signal kufunguliwa
        trade_id = adaptor.on_trade_opened(signal, execution_record)

        # Kabla ya signal execution
        safe, level, reason, enriched = adaptor.evaluate_signal(signal)

        # Baada ya position kufungwa
        adaptor.on_trade_closed(trade_id, pnl_usd, pnl_pips, "TP1_HIT")
    """
    global _adaptor
    _adaptor = AdaptorEngine(
        db_path         = db_path,
        calibrate_every = calibrate_every,
        on_calibration  = on_calibration,
        on_danger       = on_danger,
        **kwargs,
    )
    return _adaptor


def shutdown_adaptor() -> None:
    global _adaptor
    _adaptor = None


# =============================================================================
# SEHEMU 12 ║ CONVENIENCE FUNCTIONS
# =============================================================================

def evaluate_signal(signal: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Shorthand — tathmini signal na rudisha (safe, reason, enriched_signal).

    from ADAPTOR import evaluate_signal
    safe, reason, enriched = evaluate_signal(signal_dict)
    """
    adaptor = get_adaptor()
    if not adaptor:
        return True, "", signal
    safe, level, reason, enriched = adaptor.evaluate_signal(signal)
    return safe, reason, enriched


def record_trade_opened(signal: Dict[str, Any], **kwargs) -> str:
    """Shorthand — hifadhi trade iliyofunguliwa."""
    adaptor = get_adaptor()
    if not adaptor:
        return ""
    return adaptor.on_trade_opened(signal, **kwargs)


def record_trade_closed(
    trade_id: str, pnl_usd: float, pnl_pips: float,
    close_reason: str, **kwargs
) -> None:
    """Shorthand — hifadhi matokeo ya trade."""
    adaptor = get_adaptor()
    if adaptor:
        adaptor.on_trade_closed(trade_id, pnl_usd, pnl_pips,
                                 close_reason, **kwargs)


# =============================================================================
# SEHEMU 13 ║ DEMO / SELF-TEST
# =============================================================================

def _run_self_test() -> None:
    """Self-test ya ADAPTOR.py — inatumia in-memory database."""
    import tempfile, os as _os

    print("=" * 64)
    print("  🧠 ADAPTOR.py — Self Test")
    print("=" * 64)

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

    # Tumia temporary database
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name

    try:
        print("\n  ── TradeJournal ──")
        journal = TradeJournal(db_path)

        # Unda trades za test
        for i in range(60):
            rec = TradeRecord(
                trade_id     = f"TEST{i:04d}",
                signal_id    = f"SIG{i:04d}",
                ticket       = 10000 + i,
                symbol       = "XAUUSDm" if i % 2 == 0 else "EURUSDm",
                direction    = "BUY" if i % 3 != 0 else "SELL",
                timeframe    = "H1",
                mode         = "INTRADAY",
                session      = ["LONDON","NEW_YORK","NY_LONDON_OVL"][i % 3],
                is_kill_zone = i % 4 == 0,
                entry_price  = 2400.0 + i * 0.5,
                sl           = 2385.0 + i * 0.5,
                tp1          = 2430.0 + i * 0.5,
                lot          = 0.01,
                sl_pips      = 150.0,
                tp1_pips     = 300.0,
                rr_ratio     = 2.0,
                confidence   = 0.65 + (i % 10) * 0.02,
                signal_score = 60.0 + i % 20,
                htf_bias     = "BULLISH" if i % 2 == 0 else "BEARISH",
                atr          = 1.5,
                atr_pips     = 15.0,
                rsi_14       = 50.0 + (i % 30 - 15),
                adx          = 25.0 + i % 20,
                ema_trend    = "BULLISH",
                vwap_position= "ABOVE",
                spread_pips  = 2.5,
                market_regime= "trend_up",
                volatility   = "normal",
                last_bos     = "UP",
                last_mss     = "BULL",
                price_zone   = "DISCOUNT",
                in_ote       = i % 5 == 0,
                bpr_active   = i % 6 == 0,
                dmr          = 1.5,
                structure_score = 40.0,
                structure_bias  = "BULLISH",
                open_time    = time.time() - (60 - i) * 3600,
            )
            ok = journal.save_trade(rec)
            assert ok, f"save_trade {i} imeshindwa"

            # Sasisha matokeo
            pnl = 50.0 if i % 3 != 0 else -30.0
            outcome = TradeOutcome.WIN_TP1 if pnl > 0 else TradeOutcome.LOSS_SL
            journal.update_outcome(
                f"TEST{i:04d}", outcome, pnl, pnl / 1.0,
                "TP1_HIT" if pnl > 0 else "SL_HIT",
                close_time=time.time(),
                hold_hours=2.0,
            )

        check("save_trade 60 records", True)

        stats = journal.get_stats()
        check("get_stats total=60",     stats["total"] == 60)
        check("get_stats win_rate",     0.0 < stats["win_rate"] < 1.0)
        check("get_stats profit_factor",stats["profit_factor"] > 0)
        check("get_stats avg_pnl",      isinstance(stats["avg_pnl"], float))

        trades = journal.get_trades(symbol="XAUUSDm")
        check("get_trades by symbol",   len(trades) > 0)

        trades_s = journal.get_trades(session="LONDON")
        check("get_trades by session",  len(trades_s) > 0)

        consec = journal.get_consecutive_losses()
        check("get_consecutive_losses", isinstance(consec, int))

        recent = journal.get_recent_trades_count(minutes=120)
        check("get_recent_trades",      recent >= 0)

        print("\n  ── MistakeClassifier ──")
        mc = MistakeClassifier()
        # Kosa: SL_TOO_TIGHT
        rec_loss = TradeRecord(
            pnl_usd=-.50, outcome=TradeOutcome.LOSS_SL,
            max_profit_pips=10.0, sl_pips=150.0,
            session="LONDON", confidence=0.65,
            signal_score=65.0,
            last_bos="UP", last_mss="BULL", bpr_active=True,
            structure_score=40.0, spread_pips=2.5,
            symbol="XAUUSDm", direction="BUY",
            htf_bias="BULLISH", rsi_14=55.0, adx=30.0,
            atr_pips=150.0,
        )
        mt, notes, lesson = mc.classify(rec_loss)
        check("MistakeClassifier sl_tight", mt == MistakeType.SL_TOO_TIGHT,
              f"got {mt.value}")

        # Biashara nzuri — hakuna kosa
        rec_win = TradeRecord(
            pnl_usd=100.0, outcome=TradeOutcome.WIN_TP1,
            confidence=0.75, signal_score=72.0,
        )
        mt2, _, _ = mc.classify(rec_win)
        check("MistakeClassifier win=NONE", mt2 == MistakeType.NONE)

        print("\n  ── SLTPOptimizer ──")
        opt    = SLTPOptimizer(journal)
        params = opt.get_recommended_params("XAUUSDm", "LONDON")
        check("SLTPOptimizer params",   isinstance(params, dict))
        check("SLTPOptimizer sl_mult",  params["sl_atr_multiplier"] > 0)
        check("SLTPOptimizer rr_ratio", params["tp_rr_ratio"] > 0)

        print("\n  ── ConfidenceCalibrator ──")
        cc    = ConfidenceCalibrator(journal)
        adj_c = cc.calibrate("XAUUSDm", days=90)
        check("ConfidenceCalibrator returns dict", isinstance(adj_c, dict))
        thr = cc.get_min_confidence("XAUUSDm")
        check("get_min_confidence 0-1", 0.40 <= thr <= 0.90)

        print("\n  ── PatternLibrary ──")
        tmp = TradeRecord(
            symbol="XAUUSDm", direction="BUY", session="LONDON",
            timeframe="H1", ema_trend="BULLISH", htf_bias="BULLISH",
            vwap_position="ABOVE", price_zone="DISCOUNT",
            last_bos="UP", last_mss="BULL", in_ote=True,
            bpr_active=True, rsi_14=55.0, adx=30.0,
        )
        ph  = tmp.compute_pattern_hash()
        check("compute_pattern_hash len=16", len(ph) == 16)
        pl  = PatternLibrary(journal)
        stats_p = pl.lookup(ph)
        check("PatternLibrary lookup returns dict", isinstance(stats_p, dict))

        print("\n  ── DangerDetector ──")
        dd     = DangerDetector(journal)
        signal = {
            "symbol": "XAUUSDm", "direction": "BUY",
            "session": "LONDON", "confidence": 0.70,
            "score": 70.0, "spread_pips": 2.5,
        }
        dangers = dd.analyze(signal)
        check("DangerDetector returns list", isinstance(dangers, list))
        safe, level, reason = dd.is_safe_to_trade(signal)
        check("is_safe_to_trade bool",    isinstance(safe, bool))
        check("DangerLevel enum",         isinstance(level, DangerLevel))

        # Bad signal — OFF_PEAK
        bad_sig = {**signal, "session": "OFF_PEAK", "confidence": 0.40}
        bad_dangers = dd.analyze(bad_sig)
        check("OFF_PEAK blocked",
              any(d.auto_block for d in bad_dangers if d.type == "BAD_SESSION"))

        print("\n  ── BrokerProfiler ──")
        bp = BrokerProfiler(journal)
        for _ in range(10):
            bp.record_execution("EXNESS_MT5","XAUUSDm", 2.5, 0.3, 50, "LONDON")
        spread = bp.get_typical_spread("EXNESS_MT5","XAUUSDm","LONDON")
        check("BrokerProfiler typical spread", spread > 0)
        slip = bp.get_avg_slippage("EXNESS_MT5","XAUUSDm")
        check("BrokerProfiler avg slippage", slip >= 0)

        print("\n  ── AdaptorEngine ──")
        adaptor = AdaptorEngine(db_path=db_path, calibrate_every=50)
        adaptor._journal  = journal
        adaptor._danger   = DangerDetector(journal)
        adaptor._sltp_opt = SLTPOptimizer(journal)
        adaptor._conf_cal = ConfidenceCalibrator(journal)
        adaptor._patterns = PatternLibrary(journal)
        adaptor._broker   = BrokerProfiler(journal)
        check("AdaptorEngine init", adaptor is not None)

        # Test evaluate_signal
        test_signal = {
            "symbol": "XAUUSDm", "direction": "BUY",
            "session": "LONDON", "confidence": 0.72,
            "score": 68.0, "spread_pips": 2.5,
            "lot": 0.01, "sl": 2390.0, "tp1": 2420.0,
            "entry_price": 2400.0,
        }
        safe2, level2, reason2, enriched = adaptor.evaluate_signal(test_signal)
        check("evaluate_signal returns bool",     isinstance(safe2, bool))
        check("evaluate_signal returns DangerLevel",isinstance(level2, DangerLevel))
        # _pattern_hash ipo kama signal haijazuiwa
        check("evaluate_signal enriches signal",  "_pattern_hash" in enriched or not safe2)

        # Test on_trade_opened
        trade_id = adaptor.on_trade_opened(test_signal)
        check("on_trade_opened returns id",        len(trade_id) > 0)

        # Test on_trade_closed
        adaptor.on_trade_closed(trade_id, 50.0, 50.0, "TP1_HIT", hold_hours=2.0)
        check("on_trade_closed no error",           True)

        # Test get_adjustments
        adj = adaptor.get_adjustments()
        check("get_adjustments LearningAdjustments", isinstance(adj, LearningAdjustments))

        # Test get_daily_report
        report = adaptor.get_daily_report()
        check("get_daily_report dict", isinstance(report, dict))
        check("report has performance", "performance" in report)
        check("report has mistakes",    "mistakes" in report)

        # Test TradeRecord fingerprint consistency
        r1 = TradeRecord(symbol="XAUUSDm", direction="BUY", session="LONDON",
                         timeframe="H1", ema_trend="BULLISH", htf_bias="BULLISH",
                         vwap_position="ABOVE", price_zone="DISCOUNT",
                         last_bos="UP", last_mss="BULL", in_ote=True,
                         bpr_active=True, rsi_14=55.0, adx=30.0)
        r2 = TradeRecord(symbol="XAUUSDm", direction="BUY", session="LONDON",
                         timeframe="H1", ema_trend="BULLISH", htf_bias="BULLISH",
                         vwap_position="ABOVE", price_zone="DISCOUNT",
                         last_bos="UP", last_mss="BULL", in_ote=True,
                         bpr_active=True, rsi_14=57.0, adx=32.0)
        check("Pattern hash consistent",
              r1.compute_pattern_hash() == r2.compute_pattern_hash())

    finally:
        try:
            _os.unlink(db_path)
        except Exception:
            pass

    print("\n" + "─"*64)
    print(f"  Tests: {passed+failed} | ✅ {passed} | ❌ {failed}")
    if failed == 0:
        print("  🎉 Tests ZOTE zimepita!")
    else:
        print(f"  ⚠️  Tests {failed} zimeshindwa")
    print("─"*64 + "\n")


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]

    if not args or args[0] == "test":
        _run_self_test()

    elif args[0] == "report":
        adaptor = init_adaptor()
        adaptor.print_learning_report()

    elif args[0] == "stats":
        adaptor = init_adaptor()
        stats = adaptor.get_stats()
        print(json.dumps(stats, indent=2, default=str))

    else:
        print("MATUMIZI:")
        print("  python ADAPTOR.py test")
        print("  python ADAPTOR.py report")
        print("  python ADAPTOR.py stats")
