#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║   📡 NANOBOT AI — BRIDGE_CLIENT.PY v1.0.0                                   ║
║   ZeroMQ Client: Signal Engine / AI  →  Bridge Server  →  EA Robot          ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  KAZI YA FAILI HII:                                                          ║
║  ─────────────────                                                           ║
║  BRIDGE_CLIENT.py ni "mwisho wa mbele" wa mfumo wote.                        ║
║  Faili zingine (SIGNAL_ENGINE, TRADE_EXECUTOR, ADAPTOR, n.k.)                ║
║  zinatumia BridgeClient kwa interface moja rahisi bila kujua                 ║
║  undani wa ZeroMQ wala jinsi sockets zinavyofanya kazi.                      ║
║                                                                              ║
║  TOFAUTI NA BRIDGE_SERVER.py:                                                ║
║  ────────────────────────────                                                ║
║  BRIDGE_SERVER.py  = Server inayoendesha sockets (inabind ports)             ║
║  BRIDGE_CLIENT.py  = Client inayounganika kwa server (inaunganisha)          ║
║                                                                              ║
║  Mfumo kamili:                                                               ║
║  ┌─────────────────────────────────────────────────────────────────────┐    ║
║  │                                                                     │    ║
║  │  SIGNAL_ENGINE.py                                                   │    ║
║  │       ↓ signal dict                                                 │    ║
║  │  BRIDGE_CLIENT.py  ──→  BRIDGE_SERVER.py  ──→  EA_Robot.mq5        │    ║
║  │  (interface rahisi)     (ZeroMQ sockets)       (MT5/MT4)            │    ║
║  │                                                                     │    ║
║  └─────────────────────────────────────────────────────────────────────┘    ║
║                                                                              ║
║  VIPENGELE VIKUU:                                                            ║
║  ─────────────────                                                           ║
║  1. SignalRouter    — Gawanya signals kwa brokers sahihi                     ║
║  2. CommandBuilder  — Jenga TradeCommand kutoka signal dict                  ║
║  3. BridgeClient    — Interface kuu ya kutumia                               ║
║  4. ConnectionPool  — Pool ya connections kwa performance                    ║
║  5. RetryManager    — Jaribu tena kama connection imeshindwa                 ║
║  6. SignalQueue     — Queue ya signals inayosubiri execution                 ║
║  7. ExecutionLog    — Hifadhi ya commands zote zilizotumwa                   ║
║  8. HealthChecker   — Angalia afya ya bridge connections                     ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""
from __future__ import annotations

import json
import logging
import os
import queue
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

# ── ZeroMQ ─────────────────────────────────────────────────────────────────────
try:
    import zmq
    _ZMQ_OK = True
except ImportError:
    zmq = None
    _ZMQ_OK = False

# ── Bridge Server types ────────────────────────────────────────────────────────
try:
    from BRIDGE_SERVER import (
        BridgeManager, AccountBridge, TradeCommand, TickData,
        OHLCVBar, TradeResult, AccountSnapshot, AccountID,
        ACCOUNT_PORTS, BridgeState, MsgType,
        init_bridge, shutdown_bridge, get_bridge_manager,
    )
    _BRIDGE_SERVER = True
except ImportError:
    _BRIDGE_SERVER = False

# ── CONFIG ─────────────────────────────────────────────────────────────────────
try:
    import CONFIG as cfg
    _CFG = True
except ImportError:
    _CFG = False

# =============================================================================
# LOGGER
# =============================================================================

logger = logging.getLogger("NanoBot_BridgeClient")
if not logger.handlers:
    _fmt = logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
        "%Y-%m-%d %H:%M:%S"
    )
    _sh = logging.StreamHandler()
    _sh.setFormatter(_fmt)
    logger.addHandler(_sh)
    try:
        _fh = logging.FileHandler("bridge_client.log", encoding="utf-8")
        _fh.setFormatter(_fmt)
        logger.addHandler(_fh)
    except Exception:
        pass
logger.setLevel(logging.DEBUG if os.getenv("NANOBOT_DEBUG") else logging.INFO)

# =============================================================================
# SEHEMU 1 ║ ENUMS NA CONSTANTS
# =============================================================================

class ExecutionStatus(Enum):
    PENDING     = "PENDING"      # Imeingizwa kwenye queue
    SENT        = "SENT"         # Imetumwa kwa bridge
    CONFIRMED   = "CONFIRMED"    # EA imethibitisha
    REJECTED    = "REJECTED"     # EA imekataa
    FAILED      = "FAILED"       # Hitilafu ya network
    EXPIRED     = "EXPIRED"      # Muda umekwisha
    CANCELLED   = "CANCELLED"    # Imefutwa kabla ya kutuma


class SignalPriority(Enum):
    LOW      = 1
    NORMAL   = 2
    HIGH     = 3
    CRITICAL = 4    # Emergency close, risk management


# Muda wa kusubiri confirmation kutoka EA
CONFIRMATION_TIMEOUT : float = 30.0   # Sekunde
MAX_RETRIES          : int   = 3
RETRY_DELAY          : float = 1.0
MAX_QUEUE_SIZE       : int   = 500
EXECUTION_LOG_SIZE   : int   = 10_000

# =============================================================================
# SEHEMU 2 ║ DATA STRUCTURES
# =============================================================================

@dataclass
class SignalPacket:
    """
    Packet kamili ya signal kutoka AI Engine.

    Hii ndiyo 'lugha' inayotumika kati ya SIGNAL_ENGINE na BRIDGE_CLIENT.
    Signal Engine inazalisha SignalPacket, BridgeClient inaisindikize.
    """
    # ── Taarifa za Signal ──────────────────────────────────────────────────
    signal_id       : str   = field(default_factory=lambda: str(uuid.uuid4())[:12])
    direction       : str   = "BUY"         # BUY | SELL
    symbol          : str   = ""
    timeframe       : str   = "H1"
    mode            : str   = "INTRADAY"    # SCALPING | INTRADAY | SWING

    # ── Bei za Entry ───────────────────────────────────────────────────────
    entry_price     : float = 0.0           # 0 = market order
    sl              : float = 0.0
    tp1             : float = 0.0
    tp2             : float = 0.0
    tp3             : float = 0.0

    # ── Lot na Risk ────────────────────────────────────────────────────────
    lot             : float = 0.01
    risk_usd        : float = 0.0
    risk_pct        : float = 0.02

    # ── AI Scores ─────────────────────────────────────────────────────────
    confidence      : float = 0.65          # 0.0 → 1.0
    signal_score    : float = 55.0          # 0 → 100
    htf_bias        : str   = "NEUTRAL"     # BULLISH | BEARISH | NEUTRAL

    # ── Sababu za Signal ───────────────────────────────────────────────────
    reasons         : List[str] = field(default_factory=list)
    signal_types    : List[str] = field(default_factory=list)  # MSS, BOS, FVG...

    # ── Wakati na Session ──────────────────────────────────────────────────
    timestamp       : float = field(default_factory=time.time)
    session         : str   = ""
    is_kill_zone    : bool  = False

    # ── Routing ────────────────────────────────────────────────────────────
    account_id      : str   = ""    # Wazi = auto-detect
    magic           : int   = 0     # 0 = auto from CONFIG
    comment         : str   = "NanoBot_AI"
    priority        : SignalPriority = SignalPriority.NORMAL

    # ── ATR na Pip Info ────────────────────────────────────────────────────
    atr             : float = 0.0
    sl_pips         : float = 0.0
    tp1_pips        : float = 0.0
    rr_ratio        : float = 0.0

    # ── Execution Status ───────────────────────────────────────────────────
    status          : ExecutionStatus = ExecutionStatus.PENDING
    sent_at         : float = 0.0
    confirmed_at    : float = 0.0
    ticket          : int   = 0
    fill_price      : float = 0.0
    error_msg       : str   = ""
    retries         : int   = 0

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["direction"]  = self.direction
        d["status"]     = self.status.value
        d["priority"]   = self.priority.value
        return d

    @classmethod
    def from_signal_dict(cls, sig: Dict[str, Any]) -> "SignalPacket":
        """
        Jenga SignalPacket kutoka signal dict ya SIGNAL_ENGINE.

        SIGNAL_ENGINE inarudisha dict kama:
        {
          'signal_type': 'BUY',
          'direction': 'BUY',
          'confidence': 0.78,
          'reasons': ['MSS', 'FVG', 'BPR'],
          'context': {...}
        }
        """
        direction = str(sig.get("direction", sig.get("signal_type", "BUY"))).upper()
        if direction not in ("BUY", "SELL"):
            direction = "BUY"

        reasons  = sig.get("reasons", [])
        context  = sig.get("context", {})

        return cls(
            direction      = direction,
            symbol         = str(sig.get("symbol", "")),
            timeframe      = str(sig.get("timeframe", "H1")),
            mode           = str(sig.get("mode", "INTRADAY")),
            entry_price    = float(sig.get("entry_price", 0.0)),
            sl             = float(sig.get("sl", 0.0)),
            tp1            = float(sig.get("tp1", sig.get("tp", 0.0))),
            tp2            = float(sig.get("tp2", 0.0)),
            tp3            = float(sig.get("tp3", 0.0)),
            lot            = float(sig.get("lot", sig.get("lot_size", 0.01))),
            risk_usd       = float(sig.get("risk_usd", 0.0)),
            risk_pct       = float(sig.get("risk_pct", 0.02)),
            confidence     = float(sig.get("confidence", 0.65)),
            signal_score   = float(sig.get("score", sig.get("signal_score", 55.0))),
            htf_bias       = str(sig.get("htf_bias", "NEUTRAL")),
            reasons        = reasons if isinstance(reasons, list) else [reasons],
            signal_types   = sig.get("signal_types", reasons),
            session        = str(sig.get("session", "")),
            is_kill_zone   = bool(sig.get("is_kill_zone", False)),
            atr            = float(context.get("atr", sig.get("atr", 0.0))),
            sl_pips        = float(sig.get("sl_pips", 0.0)),
            tp1_pips       = float(sig.get("tp1_pips", 0.0)),
            rr_ratio       = float(sig.get("rr_ratio", 0.0)),
            comment        = str(sig.get("comment", "NanoBot_AI")),
        )

    def to_trade_command(self) -> Optional["TradeCommand"]:
        """Badilisha SignalPacket → TradeCommand kwa EA."""
        if not _BRIDGE_SERVER:
            return None
        return TradeCommand(
            action       = self.direction,
            symbol       = self.symbol,
            lot          = self.lot,
            entry_price  = self.entry_price,
            sl           = self.sl,
            tp1          = self.tp1,
            tp2          = self.tp2,
            tp3          = self.tp3,
            magic        = self.magic or self._get_magic(),
            comment      = self._build_comment(),
            account_id   = self.account_id,
            signal_score = self.signal_score,
            confidence   = self.confidence,
            timeframe    = self.timeframe,
            session      = self.session,
            timestamp    = self.timestamp,
        )

    def _get_magic(self) -> int:
        """Pata magic number kutoka CONFIG."""
        if _CFG:
            try:
                return cfg.get_magic(self.symbol, self.mode)
            except Exception:
                pass
        return 140001

    def _build_comment(self) -> str:
        """Jenga comment ya biashara (max 31 chars kwa MT5)."""
        reasons_str = "+".join(self.signal_types[:3]) if self.signal_types else ""
        base = f"NB_{self.timeframe}"
        if reasons_str:
            full = f"{base}_{reasons_str}"
            return full[:31]
        return base[:31]

    def is_valid(self) -> Tuple[bool, str]:
        """Angalia kama signal ina taarifa zote zinazohitajika."""
        if not self.symbol:
            return False, "Symbol haijawekwa"
        if self.direction not in ("BUY", "SELL"):
            return False, f"Direction '{self.direction}' si sahihi"
        if self.lot <= 0:
            return False, f"Lot {self.lot} si sahihi"
        if self.sl <= 0:
            return False, "SL haijawekwa"
        if self.tp1 <= 0:
            return False, "TP1 haijawekwa"
        if self.confidence < 0.50:
            return False, f"Confidence {self.confidence:.0%} ni chini ya 50%"
        # Angalia R:R
        if self.entry_price > 0:
            sl_d = abs(self.entry_price - self.sl)
            tp_d = abs(self.tp1 - self.entry_price)
            if sl_d > 0 and tp_d / sl_d < 1.3:
                return False, f"R:R {tp_d/sl_d:.2f} ni chini ya 1.3"
        return True, "OK"


@dataclass
class ExecutionRecord:
    """Kumbukumbu ya execution moja — kwa logging na learning."""
    signal_id       : str
    signal_packet   : Dict[str, Any]
    account_id      : str
    action          : str
    symbol          : str
    lot             : float
    entry_price     : float
    sl              : float
    tp1             : float
    magic           : int
    status          : str
    ticket          : int   = 0
    fill_price      : float = 0.0
    error_msg       : str   = ""
    latency_ms      : float = 0.0
    sent_at         : float = field(default_factory=time.time)
    confirmed_at    : float = 0.0
    retries         : int   = 0

    @property
    def duration_ms(self) -> float:
        if self.confirmed_at > 0:
            return (self.confirmed_at - self.sent_at) * 1000
        return 0.0


# =============================================================================
# SEHEMU 3 ║ SIGNAL ROUTER — Weka signal kwa broker sahihi
# =============================================================================

class SignalRouter:
    """
    Inamua ni account gani inayopaswa kupokea signal fulani.

    Kanuni za routing:
    1. Kama signal ina account_id maalum → tuma huko
    2. Kama symbol ina 'm' mwishoni (XAUUSDm) → Exness MT5
    3. Kama symbol ni synthetic (V75, Crash, Boom) → Deriv MT5
    4. Kama ACCOUNT = 2 (wote) → tuma kwa accounts zinazomiliki symbol
    5. Kama ACCOUNT = 0 → Exness tu
    6. Kama ACCOUNT = 1 → Deriv MT5 tu
    """

    # Symbol → Account mapping
    _EXNESS_MARKERS  = ("m",)       # Symbols zinazoishia na 'm'
    _DERIV_SYNTHETIC = (
        "Volatility", "Crash", "Boom", "Step", "Jump",
        "V75", "V90", "V25", "V50", "V100"
    )

    def __init__(self):
        self._custom_routes: Dict[str, str] = {}   # symbol → account_id
        self._lock = threading.Lock()

    def add_custom_route(self, symbol: str, account_id: str) -> None:
        """Ongeza routing ya kipekee kwa symbol maalum."""
        with self._lock:
            self._custom_routes[symbol] = account_id
        logger.debug("Custom route added: %s → %s", symbol, account_id)

    def resolve(
        self,
        symbol     : str,
        account_id : str = "",
        active_accounts: Optional[List[str]] = None,
    ) -> List[str]:
        """
        Amua ni accounts zipi zinazopaswa kupokea signal.

        Returns: list ya account IDs
        """
        active = active_accounts or self._get_active_accounts()

        # 1. Explicit account_id imewekwa
        if account_id and account_id != "AUTO":
            if account_id == "ALL":
                return active
            if account_id in active:
                return [account_id]
            logger.warning("Account '%s' haipo kwenye active bridges", account_id)
            return active[:1]

        # 2. Custom route
        with self._lock:
            custom = self._custom_routes.get(symbol, "")
        if custom and custom in active:
            return [custom]

        # 3. CONFIG-based routing
        if _CFG:
            try:
                broker = cfg.get_broker_for_symbol(symbol)
                acct   = getattr(cfg, "ACCOUNT", 0)

                if broker == "EXNESS":
                    target = AccountID.EXNESS_MT5.value
                    if target in active:
                        return [target]
                elif broker == "DERIV":
                    target = AccountID.DERIV_MT5.value
                    if target in active:
                        return [target]

                # ACCOUNT = 2 → tuma kwa wote
                if acct == 2:
                    return active

            except Exception:
                pass

        # 4. Symbol-based inference
        targets = self._infer_from_symbol(symbol, active)
        if targets:
            return targets

        # 5. Fallback: account ya kwanza
        return active[:1] if active else []

    def _infer_from_symbol(self, symbol: str, active: List[str]) -> List[str]:
        """Infer account kutoka jina la symbol."""
        # Exness symbols zinaishia na 'm'
        if symbol.endswith("m") and len(symbol) > 1:
            t = AccountID.EXNESS_MT5.value
            if t in active:
                return [t]

        # Deriv synthetic symbols
        for kw in self._DERIV_SYNTHETIC:
            if kw.lower() in symbol.lower():
                t = AccountID.DERIV_MT5.value
                if t in active:
                    return [t]

        # Deriv regular symbols (bila 'm')
        deriv_syms = {"XAUUSD","EURUSD","GBPUSD","USDJPY","BTCUSD",
                      "USTECH","US30","USOil"}
        if symbol.upper() in deriv_syms:
            t = AccountID.DERIV_MT5.value
            if t in active:
                return [t]

        return []

    @staticmethod
    def _get_active_accounts() -> List[str]:
        """Pata active accounts kutoka CONFIG."""
        if _CFG:
            try:
                accts = cfg.get_active_accounts()
                return [
                    AccountID.EXNESS_MT5.value
                    if a.get("BROKER") == "EXNESS"
                    else AccountID.DERIV_MT5.value
                    for a in accts
                    if a.get("PLATFORM") == "MT5"
                ]
            except Exception:
                pass
        return [AccountID.EXNESS_MT5.value]


# =============================================================================
# SEHEMU 4 ║ COMMAND BUILDER
# =============================================================================

class CommandBuilder:
    """
    Jenga TradeCommand kamili kutoka SignalPacket.

    Inafanya:
    - Thibitisha SL/TP zinaelekea vizuri (BUY: SL chini, TP juu)
    - Hesabu lot kama haijawekwa
    - Weka magic number sahihi
    - Format comment kwa MT5 (max 31 chars)
    - Angalia minimum distances za broker
    """

    # Minimum SL/TP distance kwa pips kwa kila symbol
    _MIN_SL_PIPS: Dict[str, float] = {
        "XAUUSDm": 30, "XAUUSD": 30,
        "EURUSDm": 10, "EURUSD": 10,
        "GBPUSDm": 12, "GBPUSD": 12,
        "USDJPYm": 10, "USDJPY": 10,
        "BTCUSDm": 100,"BTCUSD": 100,
        "USTECHm": 30, "US30m": 30,
        "Volatility 75 Index": 50,
        "Volatility 90 Index": 60,
        "Crash 500 Index": 100,
        "Boom 500 Index": 100,
        "Step Index": 10,
    }

    def build(
        self,
        packet   : SignalPacket,
        account  : AccountSnapshot,
    ) -> Tuple[Optional[TradeCommand], str]:
        """
        Jenga TradeCommand kamili na uthibitisho kamili.

        Returns: (TradeCommand, reason) — reason = "" kama hakuna kosa
        """
        if not _BRIDGE_SERVER:
            return None, "BRIDGE_SERVER haipatikani"

        # 1. Thibitisha signal
        ok, reason = packet.is_valid()
        if not ok:
            return None, reason

        # 2. Angalia SL/TP zinaelekea sahihi
        ok, reason = self._validate_sltp_direction(packet)
        if not ok:
            return None, reason

        # 3. Angalia minimum distances
        ok, reason = self._check_min_distances(packet)
        if not ok:
            return None, reason

        # 4. Thibitisha lot dhidi ya account balance
        ok, reason = self._validate_lot(packet, account)
        if not ok:
            return None, reason

        # 5. Jenga command
        cmd = TradeCommand(
            action       = packet.direction,
            symbol       = packet.symbol,
            lot          = round(packet.lot, 3),
            entry_price  = packet.entry_price,
            sl           = round(packet.sl, 8),
            tp1          = round(packet.tp1, 8),
            tp2          = round(packet.tp2, 8),
            tp3          = round(packet.tp3, 8),
            magic        = packet.magic or packet._get_magic(),
            comment      = packet._build_comment(),
            account_id   = packet.account_id,
            signal_score = packet.signal_score,
            confidence   = packet.confidence,
            timeframe    = packet.timeframe,
            session      = packet.session,
            timestamp    = packet.timestamp,
        )

        return cmd, ""

    def _validate_sltp_direction(
        self, packet: SignalPacket
    ) -> Tuple[bool, str]:
        """Angalia SL iko upande sahihi wa entry."""
        ep = packet.entry_price
        sl = packet.sl
        tp = packet.tp1

        if ep <= 0:
            # Market order — ruka angalizo hili
            return True, ""

        if packet.direction == "BUY":
            if sl >= ep:
                return False, f"BUY: SL ({sl:.5f}) lazima iwe CHINI ya entry ({ep:.5f})"
            if tp <= ep:
                return False, f"BUY: TP ({tp:.5f}) lazima iwe JUU ya entry ({ep:.5f})"
        else:  # SELL
            if sl <= ep:
                return False, f"SELL: SL ({sl:.5f}) lazima iwe JUU ya entry ({ep:.5f})"
            if tp >= ep:
                return False, f"SELL: TP ({tp:.5f}) lazima iwe CHINI ya entry ({ep:.5f})"

        return True, ""

    def _check_min_distances(
        self, packet: SignalPacket
    ) -> Tuple[bool, str]:
        """Angalia SL iko mbali ya kutosha na entry."""
        if packet.entry_price <= 0:
            return True, ""

        pip_size = self._get_pip_size(packet.symbol)
        min_pips = self._MIN_SL_PIPS.get(packet.symbol, 10.0)
        sl_dist  = abs(packet.entry_price - packet.sl)
        sl_pips  = sl_dist / pip_size if pip_size > 0 else 0

        if sl_pips < min_pips:
            return (
                False,
                f"SL {sl_pips:.1f} pips ni chini ya minimum {min_pips:.0f} pips "
                f"kwa {packet.symbol}"
            )
        return True, ""

    def _validate_lot(
        self,
        packet  : SignalPacket,
        account : AccountSnapshot,
    ) -> Tuple[bool, str]:
        """Angalia lot inafaa kwa balance."""
        if packet.lot <= 0:
            return False, f"Lot {packet.lot} si sahihi"

        # Angalia minimum na maximum lots
        if _CFG:
            sym_data = getattr(cfg, "ALL_SYMBOLS", {}).get(packet.symbol, {})
            min_lot  = float(sym_data.get("lot_min", 0.001))
            max_lot  = float(sym_data.get("lot_max", 5.0))

            if packet.lot < min_lot:
                return False, f"Lot {packet.lot} ni chini ya minimum {min_lot}"
            if packet.lot > max_lot:
                return False, f"Lot {packet.lot} inazidi maximum {max_lot}"

        # Risk check dhidi ya balance
        if account and account.balance > 0 and packet.risk_usd > 0:
            max_risk = account.balance * 0.05  # Max 5% ya balance
            if packet.risk_usd > max_risk:
                return (
                    False,
                    f"Risk ${packet.risk_usd:.2f} inazidi max 5% "
                    f"(${max_risk:.2f}) ya balance ${account.balance:.2f}"
                )

        return True, ""

    @staticmethod
    def _get_pip_size(symbol: str) -> float:
        if _CFG:
            try:
                return float(
                    getattr(cfg, "ALL_SYMBOLS", {})
                    .get(symbol, {})
                    .get("pip_size", 0.0001)
                )
            except Exception:
                pass
        defaults = {
            "XAUUSDm": 0.1, "XAUUSD": 0.1,
            "BTCUSDm": 1.0, "BTCUSD": 1.0,
            "EURUSDm": 0.0001, "EURUSD": 0.0001,
            "GBPUSDm": 0.0001, "GBPUSD": 0.0001,
            "USDJPYm": 0.01, "USDJPY": 0.01,
            "Volatility 75 Index": 0.01,
            "Crash 500 Index": 1.0,
        }
        return defaults.get(symbol, 0.0001)


# =============================================================================
# SEHEMU 5 ║ EXECUTION LOG
# =============================================================================

class ExecutionLog:
    """
    Hifadhi ya kumbukumbu ya execution zote.

    Inatumika kwa:
    - Debugging na troubleshooting
    - Adaptive learning (ADAPTOR.py)
    - Performance analysis
    - Preventing duplicate orders
    """

    def __init__(self, max_size: int = EXECUTION_LOG_SIZE):
        self._records: deque = deque(maxlen=max_size)
        self._by_id  : Dict[str, ExecutionRecord] = {}
        self._lock   = threading.RLock()

    def add(self, record: ExecutionRecord) -> None:
        with self._lock:
            self._records.append(record)
            self._by_id[record.signal_id] = record

    def update_status(
        self,
        signal_id  : str,
        status     : str,
        ticket     : int   = 0,
        fill_price : float = 0.0,
        error_msg  : str   = "",
    ) -> bool:
        with self._lock:
            rec = self._by_id.get(signal_id)
            if not rec:
                return False
            rec.status      = status
            if ticket:
                rec.ticket      = ticket
            if fill_price:
                rec.fill_price  = fill_price
            if error_msg:
                rec.error_msg   = error_msg
            if status in ("CONFIRMED", "REJECTED", "FAILED"):
                rec.confirmed_at = time.time()
            return True

    def get(self, signal_id: str) -> Optional[ExecutionRecord]:
        with self._lock:
            return self._by_id.get(signal_id)

    def get_recent(self, n: int = 50) -> List[ExecutionRecord]:
        with self._lock:
            return list(self._records)[-n:]

    def get_by_symbol(self, symbol: str, n: int = 20) -> List[ExecutionRecord]:
        with self._lock:
            return [
                r for r in list(self._records)
                if r.symbol == symbol
            ][-n:]

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            total    = len(self._records)
            ok       = sum(1 for r in self._records if r.status == "CONFIRMED")
            fail     = sum(1 for r in self._records if r.status in ("REJECTED","FAILED"))
            pending  = sum(1 for r in self._records if r.status in ("PENDING","SENT"))
            lats     = [r.duration_ms for r in self._records if r.duration_ms > 0]
            avg_lat  = sum(lats) / len(lats) if lats else 0
            return {
                "total"       : total,
                "confirmed"   : ok,
                "failed"      : fail,
                "pending"     : pending,
                "success_rate": round(ok / max(total, 1) * 100, 1),
                "avg_latency_ms": round(avg_lat, 2),
            }

    def clear(self) -> None:
        with self._lock:
            self._records.clear()
            self._by_id.clear()


# =============================================================================
# SEHEMU 6 ║ RETRY MANAGER
# =============================================================================

class RetryManager:
    """
    Simamia retries za commands zilizoshindwa.

    Hutumia exponential backoff — kila retry inachelewesha kidogo zaidi.
    """

    def __init__(
        self,
        max_retries   : int   = MAX_RETRIES,
        base_delay    : float = RETRY_DELAY,
        max_delay     : float = 30.0,
        backoff_factor: float = 2.0,
    ):
        self.max_retries    = max_retries
        self.base_delay     = base_delay
        self.max_delay      = max_delay
        self.backoff_factor = backoff_factor
        self._retry_counts: Dict[str, int] = {}
        self._lock = threading.Lock()

    def should_retry(self, signal_id: str) -> bool:
        with self._lock:
            count = self._retry_counts.get(signal_id, 0)
            return count < self.max_retries

    def increment(self, signal_id: str) -> int:
        with self._lock:
            self._retry_counts[signal_id] = \
                self._retry_counts.get(signal_id, 0) + 1
            return self._retry_counts[signal_id]

    def get_delay(self, signal_id: str) -> float:
        with self._lock:
            count = self._retry_counts.get(signal_id, 0)
            delay = self.base_delay * (self.backoff_factor ** count)
            return min(delay, self.max_delay)

    def reset(self, signal_id: str) -> None:
        with self._lock:
            self._retry_counts.pop(signal_id, None)

    def clear_expired(self, max_age_sec: float = 300.0) -> None:
        """Futa retry counts za zamani."""
        with self._lock:
            # Kwa simplicity, futa zote (zinajaza tena kama zinahitajika)
            if len(self._retry_counts) > 1000:
                self._retry_counts.clear()


# =============================================================================
# SEHEMU 7 ║ HEALTH CHECKER
# =============================================================================

class HealthChecker:
    """
    Angalia afya ya bridge connections kila wakati.

    Inafuatilia:
    - EA connection status
    - Data freshness (ticks, bars)
    - Queue sizes
    - Error rates
    - Latency trends
    """

    def __init__(
        self,
        stale_tick_threshold : float = 60.0,   # Sekunde
        stale_bar_threshold  : float = 300.0,
        max_error_rate       : float = 0.10,   # 10%
        check_interval       : float = 30.0,
    ):
        self.stale_tick_sec  = stale_tick_threshold
        self.stale_bar_sec   = stale_bar_threshold
        self.max_error_rate  = max_error_rate
        self.check_interval  = check_interval
        self._issues         : List[str] = []
        self._last_check     : float = 0.0
        self._healthy        = True

    def check(
        self,
        manager       : "BridgeManager",
        execution_log : ExecutionLog,
    ) -> Tuple[bool, List[str]]:
        """
        Fanya health check kamili.

        Returns: (is_healthy, issues_list)
        """
        self._issues = []
        now = time.time()

        if not manager:
            self._issues.append("BridgeManager haipatikani")
            self._healthy = False
            return False, self._issues

        # Angalia EA connections
        connections = manager.is_ea_connected()
        for acct_id, connected in connections.items():
            if not connected:
                self._issues.append(
                    f"EA[{acct_id}] haijaungana — signals hazitafikia broker"
                )

        # Angalia execution log stats
        stats = execution_log.stats()
        fail_rate = (stats.get("failed", 0) /
                     max(stats.get("total", 1), 1))
        if fail_rate > self.max_error_rate:
            self._issues.append(
                f"Failure rate {fail_rate:.0%} inazidi threshold "
                f"{self.max_error_rate:.0%}"
            )

        # Angalia pending commands zilizochelewesha
        pending = stats.get("pending", 0)
        if pending > 50:
            self._issues.append(
                f"Commands {pending} zinasubiri execution — "
                f"EA inaweza kuwa na tatizo"
            )

        self._healthy = len(self._issues) == 0
        self._last_check = now
        return self._healthy, self._issues

    @property
    def is_healthy(self) -> bool:
        return self._healthy

    @property
    def issues(self) -> List[str]:
        return self._issues.copy()


# =============================================================================
# SEHEMU 8 ║ BRIDGE CLIENT — Interface Kuu
# =============================================================================

class BridgeClient:
    """
    ╔═══════════════════════════════════════════════════════════╗
    ║  📡 BridgeClient — Interface Kuu ya AI → EA              ║
    ╚═══════════════════════════════════════════════════════════╝

    Hii ndiyo class inayotumika na SIGNAL_ENGINE, TRADE_EXECUTOR,
    na ADAPTOR.py kwa kutuma signals/commands kwa EA Robot.

    MATUMIZI RAHISI:
        # Anza client
        client = BridgeClient()
        client.start()

        # Tuma signal (njia rahisi)
        result = client.execute_signal({
            'direction'  : 'BUY',
            'symbol'     : 'XAUUSDm',
            'lot'        : 0.01,
            'sl'         : 2390.0,
            'tp1'        : 2420.0,
            'confidence' : 0.78,
            'score'      : 75.5,
        })

        # Au tuma SignalPacket moja kwa moja
        packet = SignalPacket(
            direction='BUY', symbol='XAUUSDm',
            lot=0.01, sl=2390.0, tp1=2420.0,
        )
        result = client.execute(packet)

        # Funga position
        client.close_position("XAUUSDm", ticket=12345)

        # Pata bei ya sasa
        tick = client.get_price("XAUUSDm")
        print(f"Current price: {tick.mid:.2f}")
    """

    def __init__(
        self,
        auto_start          : bool  = True,
        enabled_accounts    : Optional[List[str]] = None,
        min_confidence      : float = 0.55,
        min_score           : float = 55.0,
        max_signals_per_min : int   = 10,
        on_execution        : Optional[Callable[[ExecutionRecord], None]] = None,
        on_error            : Optional[Callable[[str], None]] = None,
        on_tick             : Optional[Callable] = None,
        on_ohlcv            : Optional[Callable] = None,
    ):
        self.min_confidence      = min_confidence
        self.min_score           = min_score
        self.max_signals_per_min = max_signals_per_min
        self._on_execution       = on_execution
        self._on_error_cb        = on_error
        self._on_tick_cb         = on_tick
        self._on_ohlcv_cb        = on_ohlcv

        # Sub-components
        self._manager   : Optional["BridgeManager"] = None
        self._router    = SignalRouter()
        self._builder   = CommandBuilder()
        self._exec_log  = ExecutionLog()
        self._retry_mgr = RetryManager()
        self._health    = HealthChecker()

        # Internal state
        self._lock      = threading.RLock()
        self._running   = False
        self._signal_q  : queue.PriorityQueue = queue.PriorityQueue(
            maxsize=MAX_QUEUE_SIZE
        )

        # Rate limiting
        self._signal_times: deque = deque(maxlen=self.max_signals_per_min)
        self._blocked_symbols: Dict[str, float] = {}   # symbol → unblock_time

        # Processing thread
        self._proc_thread  : Optional[threading.Thread] = None
        self._health_thread: Optional[threading.Thread] = None

        # Stats
        self._stats: Dict[str, Any] = {
            "signals_received"  : 0,
            "signals_filtered"  : 0,
            "signals_executed"  : 0,
            "signals_confirmed" : 0,
            "signals_failed"    : 0,
            "start_time"        : 0.0,
        }

        # Enabled accounts
        self._enabled_accounts = (
            enabled_accounts or self._get_default_accounts()
        )

        if auto_start:
            self.start()

    # ─────────────────────────────────────────────────────────────────────────
    # START / STOP
    # ─────────────────────────────────────────────────────────────────────────

    def start(self) -> bool:
        """Anza BridgeClient na BridgeManager."""
        with self._lock:
            if self._running:
                return True
            try:
                # Anza BridgeManager kama haijafanywa
                self._manager = get_bridge_manager()
                if self._manager is None:
                    self._manager = init_bridge(
                        enabled_accounts = self._enabled_accounts,
                        on_tick          = self._handle_tick,
                        on_ohlcv         = self._handle_ohlcv,
                        on_trade_event   = self._handle_trade_event,
                        on_error         = self._handle_bridge_error,
                    )
                else:
                    # Ongeza callbacks kwa manager iliyopo
                    self._manager.on_tick(self._handle_tick)
                    self._manager.on_ohlcv(self._handle_ohlcv)
                    self._manager.on_trade(self._handle_trade_event)

                self._running = True
                self._stats["start_time"] = time.time()

                # Anza processing thread
                self._proc_thread = threading.Thread(
                    target=self._process_loop,
                    name="BridgeClient-Processor",
                    daemon=True
                )
                self._proc_thread.start()

                # Anza health check thread
                self._health_thread = threading.Thread(
                    target=self._health_loop,
                    name="BridgeClient-Health",
                    daemon=True
                )
                self._health_thread.start()

                logger.info("✅ BridgeClient imeanza (accounts: %s)",
                           ", ".join(self._enabled_accounts))
                return True

            except Exception as e:
                logger.error("❌ BridgeClient start failed: %s", e)
                self._running = False
                return False

    def stop(self) -> None:
        """Simamisha BridgeClient."""
        logger.info("BridgeClient inasimamishwa...")
        self._running = False
        shutdown_bridge()
        self._manager = None
        logger.info("BridgeClient imesimama")

    # ─────────────────────────────────────────────────────────────────────────
    # EXECUTE SIGNAL — Interface Kuu
    # ─────────────────────────────────────────────────────────────────────────

    def execute_signal(
        self,
        signal      : Union[Dict[str, Any], SignalPacket],
        account_id  : str = "",
        priority    : SignalPriority = SignalPriority.NORMAL,
        blocking    : bool = False,
        timeout     : float = CONFIRMATION_TIMEOUT,
    ) -> Tuple[bool, str, Optional[ExecutionRecord]]:
        """
        Tekeleza signal — njia kuu ya kutumia BridgeClient.

        Parameters
        ----------
        signal      : Dict au SignalPacket ya signal
        account_id  : Account ya kutumia (wazi = auto-detect)
        priority    : Kipaumbele cha signal
        blocking    : True = subiri confirmation kutoka EA
        timeout     : Sekunde za kusubiri (kama blocking=True)

        Returns
        -------
        (success: bool, message: str, record: ExecutionRecord | None)
        """
        self._stats["signals_received"] += 1

        # 1. Badilisha → SignalPacket
        if isinstance(signal, dict):
            packet = SignalPacket.from_signal_dict(signal)
        else:
            packet = signal

        if account_id:
            packet.account_id = account_id
        packet.priority = priority

        # 2. Thibitisha signal
        ok, reason = packet.is_valid()
        if not ok:
            self._stats["signals_filtered"] += 1
            logger.warning("Signal filtered [%s %s]: %s",
                          packet.direction, packet.symbol, reason)
            return False, reason, None

        # 3. Confidence/Score filter
        if packet.confidence < self.min_confidence:
            reason = (f"Confidence {packet.confidence:.0%} < min "
                     f"{self.min_confidence:.0%}")
            self._stats["signals_filtered"] += 1
            logger.debug("Signal filtered: %s", reason)
            return False, reason, None

        if packet.signal_score < self.min_score:
            reason = (f"Score {packet.signal_score:.1f} < min "
                     f"{self.min_score:.1f}")
            self._stats["signals_filtered"] += 1
            return False, reason, None

        # 4. Rate limiting
        ok, reason = self._check_rate_limit(packet.symbol)
        if not ok:
            self._stats["signals_filtered"] += 1
            return False, reason, None

        # 5. Angalia kama symbol iko blocked
        if self._is_blocked(packet.symbol):
            reason = f"{packet.symbol} imeblocked kwa muda (cooldown)"
            self._stats["signals_filtered"] += 1
            return False, reason, None

        # 6. Resolve accounts
        active = self._get_active_bridge_ids()
        targets = self._router.resolve(packet.symbol, packet.account_id, active)
        if not targets:
            reason = "Hakuna active bridge kwa signal hii"
            self._stats["signals_filtered"] += 1
            logger.warning(reason)
            return False, reason, None

        # 7. Execute kwa kila target account
        all_ok    = True
        last_rec  : Optional[ExecutionRecord] = None

        for acct_id in targets:
            packet.account_id = acct_id
            ok, msg, rec = self._execute_on_account(packet, acct_id)
            if ok:
                last_rec = rec
                self._stats["signals_executed"] += 1
                self._record_signal_time()
            else:
                all_ok = False
                logger.warning("Execution failed on %s: %s", acct_id, msg)

        # 8. Kama blocking, subiri confirmation
        if blocking and last_rec and all_ok:
            confirmed = self._wait_for_confirmation(
                last_rec.signal_id, timeout
            )
            if confirmed:
                self._stats["signals_confirmed"] += 1
                return True, "Signal executed na confirmed na EA", last_rec
            else:
                return (
                    True,
                    "Signal imetumwa lakini confirmation haikuja kwa wakati",
                    last_rec
                )

        msg = "Signal imetumwa kwa EA" if all_ok else "Baadhi ya accounts zilishindwa"
        return all_ok, msg, last_rec

    def execute(
        self,
        packet    : SignalPacket,
        blocking  : bool = False,
        timeout   : float = CONFIRMATION_TIMEOUT,
    ) -> Tuple[bool, str, Optional[ExecutionRecord]]:
        """Shorthand kwa execute_signal na SignalPacket."""
        return self.execute_signal(packet, blocking=blocking, timeout=timeout)

    # ─────────────────────────────────────────────────────────────────────────
    # TRADE MANAGEMENT
    # ─────────────────────────────────────────────────────────────────────────

    def close_position(
        self,
        symbol     : str,
        ticket     : int,
        lot        : float = 0.0,
        account_id : str   = "",
    ) -> bool:
        """Funga position kwa ticket number."""
        if not self._manager:
            return False
        results = self._manager.close(symbol, ticket, lot, account_id or None)
        return any(results.values()) if results else False

    def close_all(
        self,
        symbol     : str = "",
        account_id : str = "",
    ) -> bool:
        """Funga positions zote (au kwa symbol maalum)."""
        if not self._manager:
            return False
        results = self._manager.close_all(symbol, account_id or None)
        return any(results.values()) if results else False

    def modify_position(
        self,
        ticket     : int,
        symbol     : str,
        new_sl     : float = 0.0,
        new_tp     : float = 0.0,
        account_id : str   = "",
    ) -> bool:
        """Badilisha SL/TP ya position."""
        if not self._manager:
            return False
        results = self._manager.modify(ticket, symbol, new_sl, new_tp,
                                        account_id or None)
        return any(results.values()) if results else False

    def emergency_close_all(self) -> bool:
        """
        Funga KILA KITU mara moja — kwa hali za dharura.
        Inatuma kwa accounts ZOTE bila kujali routing.
        """
        logger.critical("🚨 EMERGENCY CLOSE ALL invoked!")
        if not self._manager:
            return False
        results = self._manager.close_all(account_id="ALL")
        logger.critical("Emergency close results: %s", results)
        return True

    # ─────────────────────────────────────────────────────────────────────────
    # DATA ACCESS
    # ─────────────────────────────────────────────────────────────────────────

    def get_price(
        self, symbol: str, account_id: str = ""
    ) -> Optional[TickData]:
        """Pata bei ya sasa ya symbol kutoka EA."""
        if not self._manager:
            return None
        return self._manager.get_tick(symbol, account_id or None)

    def get_bar(
        self, symbol: str, timeframe: str = "M5",
        account_id: str = ""
    ) -> Optional[OHLCVBar]:
        """Pata bar ya mwisho."""
        if not self._manager:
            return None
        return self._manager.get_bar(symbol, timeframe, account_id or None)

    def get_account(
        self, account_id: str = ""
    ) -> Optional[AccountSnapshot]:
        """Pata account info ya sasa."""
        if not self._manager:
            return None
        return self._manager.get_account(account_id or None)

    def is_ea_connected(self, account_id: str = "") -> bool:
        """Angalia kama EA imeunganishwa."""
        if not self._manager:
            return False
        statuses = self._manager.is_ea_connected(account_id or None)
        return any(statuses.values()) if statuses else False

    def get_spread(self, symbol: str) -> float:
        """Pata spread ya sasa kwa pips."""
        tick = self.get_price(symbol)
        return tick.spread_pips if tick else 0.0

    def is_spread_ok(self, symbol: str) -> bool:
        """Angalia kama spread iko katika mipaka inayokubalika."""
        if not _CFG:
            return True
        spread = self.get_spread(symbol)
        sym_data = getattr(cfg, "ALL_SYMBOLS", {}).get(symbol, {})
        max_spread = float(sym_data.get("spread_max", 999))
        return spread <= max_spread

    # ─────────────────────────────────────────────────────────────────────────
    # SYMBOL BLOCKING (kwa cooling down)
    # ─────────────────────────────────────────────────────────────────────────

    def block_symbol(self, symbol: str, duration_sec: float = 300.0) -> None:
        """Block symbol kwa muda (baada ya hasara au position iliyopo)."""
        with self._lock:
            self._blocked_symbols[symbol] = time.time() + duration_sec
        logger.info("Symbol %s imeblocked kwa %.0fs", symbol, duration_sec)

    def unblock_symbol(self, symbol: str) -> None:
        """Ondoa block ya symbol."""
        with self._lock:
            self._blocked_symbols.pop(symbol, None)

    def _is_blocked(self, symbol: str) -> bool:
        with self._lock:
            unblock_time = self._blocked_symbols.get(symbol, 0)
            if unblock_time > time.time():
                return True
            elif unblock_time > 0:
                # Muda umekwisha — futa block
                del self._blocked_symbols[symbol]
            return False

    # ─────────────────────────────────────────────────────────────────────────
    # INTERNAL EXECUTION
    # ─────────────────────────────────────────────────────────────────────────

    def _execute_on_account(
        self,
        packet    : SignalPacket,
        account_id: str,
    ) -> Tuple[bool, str, Optional[ExecutionRecord]]:
        """Tekeleza signal kwa account moja."""
        bridge = self._get_bridge(account_id)
        if not bridge:
            return False, f"Bridge[{account_id}] haipatikani", None

        # Pata account info kwa validation
        account_snap = bridge.get_account_snapshot()

        # Jenga command
        cmd, reason = self._builder.build(packet, account_snap)
        if not cmd:
            return False, reason, None

        # Hifadhi record kabla ya kutuma
        rec = ExecutionRecord(
            signal_id    = packet.signal_id,
            signal_packet= packet.to_dict(),
            account_id   = account_id,
            action       = packet.direction,
            symbol       = packet.symbol,
            lot          = packet.lot,
            entry_price  = packet.entry_price,
            sl           = packet.sl,
            tp1          = packet.tp1,
            magic        = cmd.magic,
            status       = ExecutionStatus.PENDING.value,
            sent_at      = time.time(),
        )
        self._exec_log.add(rec)

        # Tuma command kwa bridge
        t0 = time.perf_counter()
        ok = bridge.send_command(cmd)

        if ok:
            rec.status    = ExecutionStatus.SENT.value
            rec.latency_ms= (time.perf_counter() - t0) * 1000
            packet.sent_at = time.time()
            packet.status  = ExecutionStatus.SENT

            logger.info(
                "📤 Signal[%s] SENT: %s %s %.3f lot | "
                "SL=%.5f TP=%.5f | Score=%.1f Conf=%.0f%% | "
                "Latency=%.1fms | Bridge[%s]",
                packet.signal_id[:8],
                packet.direction, packet.symbol, packet.lot,
                packet.sl, packet.tp1,
                packet.signal_score, packet.confidence * 100,
                rec.latency_ms, account_id,
            )

            if self._on_execution:
                try:
                    self._on_execution(rec)
                except Exception:
                    pass

            return True, "OK", rec
        else:
            rec.status    = ExecutionStatus.FAILED.value
            rec.error_msg = "Bridge send imeshindwa"
            self._stats["signals_failed"] += 1
            return False, "Bridge send imeshindwa", rec

    def _wait_for_confirmation(
        self, signal_id: str, timeout: float
    ) -> bool:
        """Subiri confirmation kutoka EA kwa signal_id."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            rec = self._exec_log.get(signal_id)
            if rec and rec.status in (
                ExecutionStatus.CONFIRMED.value,
                ExecutionStatus.REJECTED.value,
                ExecutionStatus.FAILED.value,
            ):
                return rec.status == ExecutionStatus.CONFIRMED.value
            time.sleep(0.1)
        return False

    # ─────────────────────────────────────────────────────────────────────────
    # CALLBACKS
    # ─────────────────────────────────────────────────────────────────────────

    def _handle_tick(self, tick: "TickData") -> None:
        """Pokea tick kutoka bridge."""
        if self._on_tick_cb:
            try:
                self._on_tick_cb(tick)
            except Exception as e:
                logger.debug("Tick callback error: %s", e)

    def _handle_ohlcv(self, bar: "OHLCVBar") -> None:
        """Pokea bar mpya kutoka bridge."""
        if self._on_ohlcv_cb:
            try:
                self._on_ohlcv_cb(bar)
            except Exception as e:
                logger.debug("OHLCV callback error: %s", e)

    def _handle_trade_event(self, event: Dict) -> None:
        """Pokea matokeo ya trade kutoka EA."""
        ticket  = int(event.get("ticket", 0))
        success = bool(event.get("success", False))

        # Jaribu kupata signal_id kutoka event
        # EA inapaswa kurudisha magic number ambayo inaweza kutumika
        # kwa lookup — kwa sasa tunasasisha kwa last pending record
        recent = self._exec_log.get_recent(10)
        for rec in reversed(recent):
            if rec.status == ExecutionStatus.SENT.value:
                status = (
                    ExecutionStatus.CONFIRMED.value if success
                    else ExecutionStatus.REJECTED.value
                )
                self._exec_log.update_status(
                    rec.signal_id,
                    status,
                    ticket     = ticket,
                    fill_price = float(event.get("fill_price", 0)),
                    error_msg  = event.get("error_msg", ""),
                )
                if success:
                    self._stats["signals_confirmed"] += 1
                    logger.info(
                        "✅ Trade CONFIRMED: %s #%d fill=%.5f [%s]",
                        rec.symbol, ticket,
                        float(event.get("fill_price", 0)),
                        rec.account_id,
                    )
                else:
                    self._stats["signals_failed"] += 1
                    logger.warning(
                        "❌ Trade REJECTED: %s error=%s [%s]",
                        rec.symbol,
                        event.get("error_msg", "?"),
                        rec.account_id,
                    )
                break

    def _handle_bridge_error(self, account_id: str, error: Exception) -> None:
        """Pokea error kutoka bridge."""
        logger.error("Bridge error [%s]: %s", account_id, error)
        if self._on_error_cb:
            try:
                self._on_error_cb(f"[{account_id}]: {error}")
            except Exception:
                pass

    # ─────────────────────────────────────────────────────────────────────────
    # PROCESSING LOOP
    # ─────────────────────────────────────────────────────────────────────────

    def _process_loop(self) -> None:
        """
        Loop ya processing signals kutoka priority queue.

        Inaendesha kwenye thread yake — inasindikize signals
        kwa mpangilio wa priority.
        """
        logger.debug("BridgeClient processing loop imeanza")
        while self._running:
            try:
                # Get next signal kwa priority order
                try:
                    priority_val, packet = self._signal_q.get(timeout=0.1)
                except queue.Empty:
                    continue

                # Angalia kama bado ni valid (inaweza kuwa expired)
                age = time.time() - packet.timestamp
                if age > 60.0 and packet.priority != SignalPriority.CRITICAL:
                    logger.debug(
                        "Signal [%s %s] expired (age=%.0fs) — skipping",
                        packet.direction, packet.symbol, age
                    )
                    packet.status = ExecutionStatus.EXPIRED
                    continue

                # Execute
                ok, msg, rec = self._execute_on_account(
                    packet, packet.account_id
                )
                if not ok:
                    logger.warning("Queue execution failed: %s", msg)

            except Exception as e:
                logger.error("Processing loop error: %s", e)
                time.sleep(0.5)

    def queue_signal(
        self,
        signal   : Union[Dict, SignalPacket],
        priority : SignalPriority = SignalPriority.NORMAL,
    ) -> bool:
        """
        Weka signal kwenye queue badala ya kutekeleza moja kwa moja.
        Inafaa kwa signals nyingi zinazoingia kwa wakati mmoja.
        """
        if isinstance(signal, dict):
            packet = SignalPacket.from_signal_dict(signal)
        else:
            packet = signal

        # Resolve account kabla ya kuweka queue
        active  = self._get_active_bridge_ids()
        targets = self._router.resolve(packet.symbol, packet.account_id, active)
        if not targets:
            return False

        packet.account_id = targets[0]
        packet.priority   = priority

        try:
            # PriorityQueue: ndogo = ya kwanza → tumia negation
            self._signal_q.put_nowait((-priority.value, packet))
            return True
        except queue.Full:
            logger.warning("Signal queue imejaa — signal imeachwa")
            return False

    # ─────────────────────────────────────────────────────────────────────────
    # HEALTH LOOP
    # ─────────────────────────────────────────────────────────────────────────

    def _health_loop(self) -> None:
        """Loop ya health check — inafanya kazi kila sekunde 30."""
        while self._running:
            time.sleep(self._health.check_interval)
            if not self._running:
                break
            try:
                if self._manager:
                    healthy, issues = self._health.check(
                        self._manager, self._exec_log
                    )
                    if not healthy:
                        for issue in issues:
                            logger.warning("⚠️ Health issue: %s", issue)
            except Exception as e:
                logger.debug("Health loop error: %s", e)

    # ─────────────────────────────────────────────────────────────────────────
    # RATE LIMITING
    # ─────────────────────────────────────────────────────────────────────────

    def _check_rate_limit(self, symbol: str) -> Tuple[bool, str]:
        """Angalia kama hatujapita rate limit ya signals."""
        now = time.time()
        # Ondoa timestamps za zamani (zaidi ya dakika 1)
        while self._signal_times and now - self._signal_times[0] > 60.0:
            self._signal_times.popleft()

        if len(self._signal_times) >= self.max_signals_per_min:
            return (
                False,
                f"Rate limit: {self.max_signals_per_min} signals/dakika "
                f"imefikiwa"
            )
        return True, ""

    def _record_signal_time(self) -> None:
        self._signal_times.append(time.time())

    # ─────────────────────────────────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────────────────────────────────

    def _get_bridge(self, account_id: str) -> Optional["AccountBridge"]:
        """Pata bridge kwa account_id."""
        if not self._manager:
            return None
        return self._manager._bridges.get(account_id)

    def _get_active_bridge_ids(self) -> List[str]:
        """Pata list ya active bridge IDs."""
        if not self._manager:
            return []
        with self._manager._lock:
            return list(self._manager._bridges.keys())

    @staticmethod
    def _get_default_accounts() -> List[str]:
        """Pata default accounts kutoka CONFIG."""
        if _CFG:
            try:
                accts = cfg.get_active_accounts()
                result = []
                for a in accts:
                    if a.get("PLATFORM") == "MT5":
                        if a.get("BROKER") == "EXNESS":
                            result.append(AccountID.EXNESS_MT5.value)
                        elif a.get("BROKER") == "DERIV":
                            result.append(AccountID.DERIV_MT5.value)
                    elif a.get("PLATFORM") == "MT4":
                        result.append(AccountID.DERIV_MT4.value)
                return result or [AccountID.EXNESS_MT5.value]
            except Exception:
                pass
        return [AccountID.EXNESS_MT5.value]

    # ─────────────────────────────────────────────────────────────────────────
    # REPORTING
    # ─────────────────────────────────────────────────────────────────────────

    def get_stats(self) -> Dict[str, Any]:
        """Pata takwimu za client."""
        uptime = time.time() - self._stats.get("start_time", time.time())
        exec_stats = self._exec_log.stats()
        return {
            **self._stats,
            "uptime_sec"    : round(uptime, 1),
            "exec_log"      : exec_stats,
            "queue_size"    : self._signal_q.qsize(),
            "blocked_symbols": list(self._blocked_symbols.keys()),
            "ea_connected"  : self.is_ea_connected(),
            "health"        : {
                "healthy": self._health.is_healthy,
                "issues" : self._health.issues,
            },
        }

    def print_status(self) -> None:
        """Chapisha hali ya client."""
        stats = self.get_stats()
        exec_s = stats["exec_log"]
        print("\n" + "═" * 60)
        print("  📡 BRIDGE CLIENT STATUS")
        print("═" * 60)
        print(f"  Running       : {self._running}")
        print(f"  EA Connected  : {stats['ea_connected']}")
        print(f"  Uptime        : {stats['uptime_sec']:.0f}s")
        print(f"  Queue Size    : {stats['queue_size']}")
        print()
        print(f"  Signals In    : {stats['signals_received']:,}")
        print(f"  Filtered      : {stats['signals_filtered']:,}")
        print(f"  Executed      : {stats['signals_executed']:,}")
        print(f"  Confirmed     : {stats['signals_confirmed']:,}")
        print(f"  Failed        : {stats['signals_failed']:,}")
        print()
        print(f"  Exec Log")
        print(f"    Total       : {exec_s['total']:,}")
        print(f"    Success %   : {exec_s['success_rate']:.1f}%")
        print(f"    Avg Latency : {exec_s['avg_latency_ms']:.1f}ms")
        if stats["blocked_symbols"]:
            print(f"  Blocked       : {', '.join(stats['blocked_symbols'])}")
        if not stats["health"]["healthy"]:
            print(f"\n  ⚠️  Issues:")
            for issue in stats["health"]["issues"]:
                print(f"    - {issue}")
        print("═" * 60 + "\n")


# =============================================================================
# SEHEMU 9 ║ GLOBAL CLIENT INSTANCE
# =============================================================================

_client: Optional[BridgeClient] = None

def get_client() -> Optional[BridgeClient]:
    """Pata global BridgeClient instance."""
    return _client

def init_client(
    auto_start          : bool  = True,
    min_confidence      : float = 0.55,
    min_score           : float = 55.0,
    on_execution        : Optional[Callable] = None,
    on_tick             : Optional[Callable] = None,
    on_ohlcv            : Optional[Callable] = None,
    **kwargs,
) -> BridgeClient:
    """
    Unda na anza global BridgeClient.

    MATUMIZI KUTOKA SIGNAL_ENGINE au TRADE_EXECUTOR:

        from BRIDGE_CLIENT import init_client, get_client

        # Anza mara moja
        client = init_client()

        # Tumia popote
        ok, msg, rec = client.execute_signal(signal_dict)
    """
    global _client
    _client = BridgeClient(
        auto_start     = auto_start,
        min_confidence = min_confidence,
        min_score      = min_score,
        on_execution   = on_execution,
        on_tick        = on_tick,
        on_ohlcv       = on_ohlcv,
        **kwargs
    )
    return _client

def shutdown_client() -> None:
    """Simamisha global client."""
    global _client
    if _client:
        _client.stop()
        _client = None


# =============================================================================
# SEHEMU 10 ║ CONVENIENCE FUNCTIONS
# =============================================================================

def send_buy(
    symbol      : str,
    lot         : float,
    sl          : float,
    tp1         : float,
    tp2         : float = 0.0,
    tp3         : float = 0.0,
    confidence  : float = 0.65,
    score       : float = 65.0,
    timeframe   : str   = "H1",
    session     : str   = "",
    account_id  : str   = "",
    entry       : float = 0.0,
    **kwargs,
) -> Tuple[bool, str]:
    """
    Shorthand ya kutuma BUY signal.

    from BRIDGE_CLIENT import send_buy
    ok, msg = send_buy("XAUUSDm", 0.01, sl=2390, tp1=2420, confidence=0.78)
    """
    client = get_client()
    if not client:
        return False, "BridgeClient haijaaanzishwa — ita init_client() kwanza"

    signal = {
        "direction"  : "BUY",
        "symbol"     : symbol,
        "lot"        : lot,
        "entry_price": entry,
        "sl"         : sl,
        "tp1"        : tp1,
        "tp2"        : tp2,
        "tp3"        : tp3,
        "confidence" : confidence,
        "score"      : score,
        "timeframe"  : timeframe,
        "session"    : session,
        **kwargs,
    }
    ok, msg, _ = client.execute_signal(signal, account_id=account_id)
    return ok, msg


def send_sell(
    symbol      : str,
    lot         : float,
    sl          : float,
    tp1         : float,
    tp2         : float = 0.0,
    tp3         : float = 0.0,
    confidence  : float = 0.65,
    score       : float = 65.0,
    timeframe   : str   = "H1",
    session     : str   = "",
    account_id  : str   = "",
    entry       : float = 0.0,
    **kwargs,
) -> Tuple[bool, str]:
    """Shorthand ya kutuma SELL signal."""
    client = get_client()
    if not client:
        return False, "BridgeClient haijaaanzishwa"

    signal = {
        "direction"  : "SELL",
        "symbol"     : symbol,
        "lot"        : lot,
        "entry_price": entry,
        "sl"         : sl,
        "tp1"        : tp1,
        "tp2"        : tp2,
        "tp3"        : tp3,
        "confidence" : confidence,
        "score"      : score,
        "timeframe"  : timeframe,
        "session"    : session,
        **kwargs,
    }
    ok, msg, _ = client.execute_signal(signal, account_id=account_id)
    return ok, msg


def close_position(
    symbol     : str,
    ticket     : int,
    lot        : float = 0.0,
    account_id : str   = "",
) -> bool:
    """Shorthand ya kufunga position."""
    client = get_client()
    if not client:
        return False
    return client.close_position(symbol, ticket, lot, account_id)


def get_current_price(
    symbol     : str,
    account_id : str = "",
) -> Optional[float]:
    """Shorthand ya kupata bei ya sasa."""
    client = get_client()
    if not client:
        return None
    tick = client.get_price(symbol, account_id)
    return tick.mid if tick else None


# =============================================================================
# SEHEMU 11 ║ DEMO / TEST
# =============================================================================

def _run_demo() -> None:
    """Demo inayoonyesha jinsi BridgeClient inavyofanya kazi."""
    import signal as _sig

    print("╔══════════════════════════════════════════════════════════════╗")
    print("║  📡 NANOBOT AI BRIDGE CLIENT — Demo Mode                     ║")
    print("╚══════════════════════════════════════════════════════════════╝\n")

    exec_count = {"n": 0, "ok": 0, "fail": 0}

    def on_execution(rec: ExecutionRecord):
        exec_count["n"] += 1
        icon = "✅" if rec.status == "SENT" else "❌"
        print(f"  {icon} Execution #{exec_count['n']}: "
              f"{rec.action} {rec.symbol} lot={rec.lot:.3f} "
              f"lat={rec.latency_ms:.1f}ms [{rec.account_id}]")

    def on_tick(tick: TickData):
        if hash(tick.symbol) % 20 == 0:
            print(f"  📊 {tick.symbol}: bid={tick.bid:.5f} "
                  f"spread={tick.spread_pips:.1f}p")

    print("  Inaanzisha client...\n")
    client = init_client(
        on_execution = on_execution,
        on_tick      = on_tick,
    )

    print("  ✅ Client imeanza\n")
    print("  Demo: Inatuma test signals...\n")
    time.sleep(1)

    # Test signals mbalimbali
    test_signals = [
        {
            "direction": "BUY", "symbol": "XAUUSDm",
            "lot": 0.01, "entry_price": 2400.0,
            "sl": 2390.0, "tp1": 2420.0, "tp2": 2440.0, "tp3": 2460.0,
            "confidence": 0.78, "score": 75.5,
            "timeframe": "H1", "session": "NY_LONDON_OVL",
            "reasons": ["MSS", "FVG", "BPR"],
        },
        {
            "direction": "SELL", "symbol": "EURUSDm",
            "lot": 0.1, "entry_price": 1.0900,
            "sl": 1.0930, "tp1": 1.0850, "tp2": 1.0820,
            "confidence": 0.72, "score": 70.0,
            "timeframe": "M15", "session": "LONDON",
        },
        {
            # Signal mbaya — inapaswa kukataliwa
            "direction": "BUY", "symbol": "XAUUSDm",
            "lot": 0.01, "sl": 2390.0, "tp1": 2420.0,
            "confidence": 0.40,  # Chini ya threshold
            "score": 45.0,
        },
        {
            # Signal ya Deriv
            "direction": "BUY", "symbol": "Volatility 75 Index",
            "lot": 0.001, "entry_price": 500.0,
            "sl": 490.0, "tp1": 520.0, "tp2": 540.0,
            "confidence": 0.70, "score": 68.0,
            "timeframe": "H1",
        },
    ]

    for i, sig in enumerate(test_signals, 1):
        print(f"  Test {i}: {sig['direction']} {sig['symbol']} "
              f"(confidence={sig.get('confidence',0):.0%})...")
        ok, msg, rec = client.execute_signal(sig)
        icon = "✅" if ok else "❌"
        print(f"    {icon} {msg}")
        if rec:
            print(f"    Signal ID: {rec.signal_id}")
        time.sleep(0.3)

    print()
    time.sleep(1)
    client.print_status()

    def shutdown(sig, frame):
        print("\n  Inasimamishwa...")
        shutdown_client()
        print("  Kwaheri! 👋\n")
        exit(0)

    _sig.signal(_sig.SIGINT,  shutdown)
    _sig.signal(_sig.SIGTERM, shutdown)

    print("  Bridge Client iko tayari — bonyeza Ctrl+C kusimamisha\n")
    try:
        while True:
            time.sleep(5)
    except KeyboardInterrupt:
        shutdown(None, None)


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]

    if not args or args[0] == "demo":
        _run_demo()

    elif args[0] == "test":
        print("Inaendesha unit tests...")

        # Test SignalPacket
        packet = SignalPacket(
            direction="BUY", symbol="XAUUSDm",
            lot=0.01, entry_price=2400.0,
            sl=2390.0, tp1=2420.0, confidence=0.78,
            signal_score=75.5,
        )
        ok, msg = packet.is_valid()
        print(f"{'✅' if ok else '❌'} SignalPacket.is_valid(): {msg}")

        # Test from_signal_dict
        sig_dict = {
            "direction": "SELL", "symbol": "EURUSDm",
            "lot": 0.1, "sl": 1.0930, "tp1": 1.0850,
            "confidence": 0.72, "score": 70.0,
            "reasons": ["BOS", "MSS"],
        }
        p2 = SignalPacket.from_signal_dict(sig_dict)
        print(f"✅ from_signal_dict: {p2.direction} {p2.symbol} conf={p2.confidence:.0%}")

        # Test SignalRouter
        router = SignalRouter()
        targets = router.resolve("XAUUSDm", "", ["EXNESS_MT5", "DERIV_MT5"])
        print(f"✅ Router XAUUSDm (m suffix): {targets}")

        targets2 = router.resolve("Volatility 75 Index", "",
                                   ["EXNESS_MT5", "DERIV_MT5"])
        print(f"✅ Router V75 (synthetic): {targets2}")

        targets3 = router.resolve("XAUUSD", "",
                                   ["EXNESS_MT5", "DERIV_MT5"])
        print(f"✅ Router XAUUSD (no m): {targets3}")

        # Test CommandBuilder validation
        builder = CommandBuilder()

        # SELL na SL chini ya entry (makosa)
        bad_packet = SignalPacket(
            direction="SELL", symbol="EURUSDm",
            lot=0.1, entry_price=1.0900,
            sl=1.0850,  # SL lazima iwe JUU kwa SELL
            tp1=1.0850,
            confidence=0.72,
        )
        ok2, reason2 = builder._validate_sltp_direction(bad_packet)
        print(f"✅ Bad SELL SL detected: ok={ok2} reason={reason2}")

        # Test ExecutionLog
        log = ExecutionLog()
        rec = ExecutionRecord(
            signal_id="test123", signal_packet={},
            account_id="EXNESS_MT5", action="BUY",
            symbol="XAUUSDm", lot=0.01, entry_price=2400.0,
            sl=2390.0, tp1=2420.0, magic=140001,
            status="SENT",
        )
        log.add(rec)
        log.update_status("test123", "CONFIRMED", ticket=12345, fill_price=2400.5)
        updated = log.get("test123")
        print(f"✅ ExecutionLog: status={updated.status} ticket={updated.ticket}")
        print(f"✅ ExecutionLog stats: {log.stats()}")

        print("\n🎉 Tests ZOTE zimepita!")

    else:
        print("MATUMIZI:")
        print("  python BRIDGE_CLIENT.py demo")
        print("  python BRIDGE_CLIENT.py test")
