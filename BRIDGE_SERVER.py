#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║   🌉 NANOBOT AI — BRIDGE_SERVER.PY v1.0.0                                   ║
║   ZeroMQ Real-Time Bridge: Python AI  ↔  EA Robot (MT5/MT4)                 ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  KAZI YA FAILI HII:                                                          ║
║  ─────────────────                                                           ║
║  Faili hii ni DARAJA kuu linalounganisha Python AI na EA Robot(s)            ║
║  kwenye MetaTrader 5 na MetaTrader 4 kwa wakati halisi.                      ║
║                                                                              ║
║  JINSI INAVYOFANYA KAZI:                                                     ║
║  ─────────────────────                                                       ║
║  1. EA Robot inatuma OHLCV data → Python kwa ZeroMQ PUSH socket             ║
║  2. Python AI inachambua data (SMC, Liquidity, Signals)                      ║
║  3. Python inatuma signal/command → EA kwa ZeroMQ PULL socket               ║
║  4. EA inatekeleza order moja kwa moja kwenye broker                         ║
║                                                                              ║
║  SOCKET ARCHITECTURE:                                                        ║
║  ────────────────────                                                        ║
║  ┌─────────────────────────────────────────────────────────────────────┐    ║
║  │  PORT 32768 (PUSH/PULL)  — EA → Python  : OHLCV + Tick data        │    ║
║  │  PORT 32769 (PULL/PUSH)  — Python → EA  : Commands (BUY/SELL/CLOSE)│    ║
║  │  PORT 32770 (PUB/SUB)   — Python → EA  : Live signals broadcast    │    ║
║  │  PORT 32771 (REQ/REP)   — Python ↔ EA  : Request/Reply (status)    │    ║
║  └─────────────────────────────────────────────────────────────────────┘    ║
║                                                                              ║
║  MULTI-ACCOUNT SUPPORT:                                                      ║
║  ──────────────────────                                                      ║
║  ┌──────────────────────────────────────────────────────────────────┐       ║
║  │  ACCOUNT_0 (Exness MT5)  → PORT_BASE = 32768                    │       ║
║  │  ACCOUNT_1 (Deriv  MT5)  → PORT_BASE = 32778 (+10)              │       ║
║  │  ACCOUNT_MT4 (Deriv MT4) → PORT_BASE = 32788 (+20)              │       ║
║  └──────────────────────────────────────────────────────────────────┘       ║
║  Kila account ina socket sets zake — hazitachanganywa kamwe!                ║
║                                                                              ║
║  DATA FORMATS (JSON):                                                        ║
║  ─────────────────────                                                       ║
║  EA → Python (OHLCV):                                                        ║
║    {"type":"TICK","symbol":"XAUUSDm","bid":2400.5,"ask":2400.8,             ║
║     "time":1703000000,"account":"EXNESS"}                                   ║
║                                                                              ║
║  Python → EA (Command):                                                      ║
║    {"action":"BUY","symbol":"XAUUSDm","lot":0.01,                           ║
║     "sl":2390.0,"tp1":2420.0,"tp2":2440.0,"magic":140001}                  ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""
from __future__ import annotations

import json
import logging
import math
import os
import queue
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

# ── ZeroMQ ─────────────────────────────────────────────────────────────────────
try:
    import zmq
    import zmq.auth
    _ZMQ_OK = True
except ImportError:
    zmq = None
    _ZMQ_OK = False
    raise ImportError(
        "ZeroMQ haipo! Sakinisha kwa:\n"
        "  pip install pyzmq\n"
        "Kisha anzisha tena."
    )

# ── CONFIG import ───────────────────────────────────────────────────────────────
try:
    import CONFIG as cfg
    _CFG = True
except ImportError:
    _CFG = False

# ─────────────────────────────────────────────────────────────────────────────
# LOGGER
# ─────────────────────────────────────────────────────────────────────────────

def _setup_logger(name: str = "NanoBot_Bridge") -> logging.Logger:
    log = logging.getLogger(name)
    if not log.handlers:
        fmt = logging.Formatter(
            "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
            "%Y-%m-%d %H:%M:%S"
        )
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        log.addHandler(sh)
        try:
            fh = logging.FileHandler("bridge_server.log", encoding="utf-8")
            fh.setFormatter(fmt)
            log.addHandler(fh)
        except Exception:
            pass
    log.setLevel(logging.DEBUG if os.getenv("NANOBOT_DEBUG") else logging.INFO)
    return log

logger = _setup_logger()

# =============================================================================
# SEHEMU 1 ║ ENUMS NA CONSTANTS
# =============================================================================

class AccountID(Enum):
    """Vitambulisho vya accounts zinazotumika."""
    EXNESS_MT5  = "EXNESS_MT5"   # Account 0 — Exness
    DERIV_MT5   = "DERIV_MT5"    # Account 1 — Deriv MT5
    DERIV_MT4   = "DERIV_MT4"    # Account MT4 — Deriv MT4


class MsgType(Enum):
    """Aina za ujumbe kati ya Python na EA."""
    # EA → Python
    TICK        = "TICK"         # Tick data ya wakati halisi
    OHLCV       = "OHLCV"        # Bar iliyokamilika
    HEARTBEAT   = "HEARTBEAT"    # EA iko hai
    TRADE_EVENT = "TRADE_EVENT"  # Trade ilifunguliwa/kufungwa
    ACCOUNT_INFO= "ACCOUNT_INFO" # Balance, equity, margin
    POSITION    = "POSITION"     # Position update
    ERROR       = "ERROR"        # Kosa kutoka EA
    STATUS      = "STATUS"       # Hali ya EA

    # Python → EA
    CMD_BUY     = "CMD_BUY"
    CMD_SELL    = "CMD_SELL"
    CMD_CLOSE   = "CMD_CLOSE"
    CMD_MODIFY  = "CMD_MODIFY"
    CMD_CLOSE_ALL = "CMD_CLOSE_ALL"
    CMD_SET_SL  = "CMD_SET_SL"
    CMD_SET_TP  = "CMD_SET_TP"
    CMD_PING    = "CMD_PING"
    CMD_GET_POSITIONS = "CMD_GET_POSITIONS"
    CMD_GET_ACCOUNT   = "CMD_GET_ACCOUNT"


class BridgeState(Enum):
    STOPPED   = "STOPPED"
    STARTING  = "STARTING"
    RUNNING   = "RUNNING"
    PAUSED    = "PAUSED"
    ERROR     = "ERROR"
    SHUTDOWN  = "SHUTDOWN"


# Port assignments kwa kila account
ACCOUNT_PORTS: Dict[str, Dict[str, int]] = {
    AccountID.EXNESS_MT5.value : {
        "data_in"   : 32768,   # EA → Python (OHLCV, ticks)
        "cmd_out"   : 32769,   # Python → EA (commands)
        "signal"    : 32770,   # Python → EA (broadcast signals)
        "rpc"       : 32771,   # REQ/REP (status queries)
    },
    AccountID.DERIV_MT5.value  : {
        "data_in"   : 32778,   # +10 from Exness ports
        "cmd_out"   : 32779,
        "signal"    : 32780,
        "rpc"       : 32781,
    },
    AccountID.DERIV_MT4.value  : {
        "data_in"   : 32788,   # +20 from Exness ports
        "cmd_out"   : 32789,
        "signal"    : 32790,
        "rpc"       : 32791,
    },
}

# Timeouts
SOCKET_TIMEOUT_MS   : int = 5_000    # 5 sekunde
HEARTBEAT_INTERVAL  : float = 10.0   # Ping kila sekunde 10
MAX_QUEUE_SIZE      : int = 10_000   # Data queue size
RECONNECT_DELAY     : float = 3.0
MAX_RECONNECTS      : int = 10
MSG_ENCODING        : str = "utf-8"

# =============================================================================
# SEHEMU 2 ║ DATA STRUCTURES
# =============================================================================

@dataclass
class TickData:
    """Tick moja ya bei kutoka EA."""
    symbol      : str
    bid         : float
    ask         : float
    last        : float
    volume      : int
    time        : float          # Unix timestamp
    spread_pips : float
    account_id  : str
    received_at : float = field(default_factory=time.time)

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2

    @property
    def dt(self) -> datetime:
        return datetime.fromtimestamp(self.time, tz=timezone.utc)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol"     : self.symbol,
            "bid"        : self.bid,
            "ask"        : self.ask,
            "last"       : self.last,
            "mid"        : self.mid,
            "volume"     : self.volume,
            "time"       : self.time,
            "spread_pips": self.spread_pips,
            "account_id" : self.account_id,
        }


@dataclass
class OHLCVBar:
    """Bar moja ya OHLCV kutoka EA."""
    symbol      : str
    timeframe   : str
    time        : float
    open        : float
    high        : float
    low         : float
    close       : float
    volume      : int
    spread      : int
    account_id  : str
    received_at : float = field(default_factory=time.time)

    @property
    def is_bullish(self) -> bool:
        return self.close >= self.open

    @property
    def body_size(self) -> float:
        return abs(self.close - self.open)

    @property
    def range_size(self) -> float:
        return self.high - self.low

    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol"    : self.symbol,
            "timeframe" : self.timeframe,
            "time"      : self.time,
            "open"      : self.open,
            "high"      : self.high,
            "low"       : self.low,
            "close"     : self.close,
            "volume"    : self.volume,
            "spread"    : self.spread,
            "account_id": self.account_id,
        }


@dataclass
class TradeCommand:
    """Command ya kutuma kwa EA ili ifungue/ifunge trade."""
    action      : str            # BUY | SELL | CLOSE | MODIFY | CLOSE_ALL
    symbol      : str
    lot         : float = 0.0
    entry_price : float = 0.0    # 0 = market price
    sl          : float = 0.0
    tp1         : float = 0.0
    tp2         : float = 0.0
    tp3         : float = 0.0
    magic       : int   = 140001
    ticket      : int   = 0      # Kwa CLOSE na MODIFY
    comment     : str   = "NanoBot_AI"
    account_id  : str   = AccountID.EXNESS_MT5.value
    signal_score: float = 0.0
    confidence  : float = 0.0
    timeframe   : str   = "H1"
    session     : str   = ""
    timestamp   : float = field(default_factory=time.time)

    def to_json(self) -> str:
        """Badilisha → JSON string kwa kutuma kwa EA."""
        return json.dumps({
            "action"      : self.action,
            "symbol"      : self.symbol,
            "lot"         : round(self.lot, 3),
            "entry_price" : round(self.entry_price, 8),
            "sl"          : round(self.sl, 8),
            "tp1"         : round(self.tp1, 8),
            "tp2"         : round(self.tp2, 8),
            "tp3"         : round(self.tp3, 8),
            "magic"       : self.magic,
            "ticket"      : self.ticket,
            "comment"     : self.comment[:31],   # MT5 limit: 31 chars
            "account_id"  : self.account_id,
            "score"       : round(self.signal_score, 2),
            "confidence"  : round(self.confidence * 100, 1),
            "timeframe"   : self.timeframe,
            "session"     : self.session,
            "ts"          : round(self.timestamp, 3),
        })

    def validate(self) -> Tuple[bool, str]:
        """Angalia kama command ni sahihi kabla ya kutuma."""
        if not self.symbol:
            return False, "Symbol haijawekwa"
        if self.action not in ("BUY","SELL","CLOSE","MODIFY","CLOSE_ALL",
                                "SET_SL","SET_TP","GET_POSITIONS","GET_ACCOUNT"):
            return False, f"Action '{self.action}' haijulikani"
        if self.action in ("BUY","SELL"):
            if self.lot <= 0:
                return False, f"Lot {self.lot} si sahihi"
            if self.sl <= 0:
                return False, "SL haijawekwa"
            if self.tp1 <= 0:
                return False, "TP1 haijawekwa"
            # Risk:Reward check
            if self.entry_price > 0 and self.sl > 0 and self.tp1 > 0:
                sl_d  = abs(self.entry_price - self.sl)
                tp_d  = abs(self.tp1 - self.entry_price)
                if sl_d > 0:
                    rr = tp_d / sl_d
                    if rr < 1.3:
                        return False, f"R:R {rr:.2f} ni chini ya 1.3"
        if self.action in ("CLOSE","MODIFY","SET_SL","SET_TP") and self.ticket <= 0:
            return False, "Ticket haijawekwa kwa CLOSE/MODIFY"
        return True, "OK"


@dataclass
class TradeResult:
    """Matokeo ya command iliyotumwa kwa EA."""
    success     : bool
    ticket      : int   = 0
    fill_price  : float = 0.0
    error_code  : int   = 0
    error_msg   : str   = ""
    account_id  : str   = ""
    timestamp   : float = field(default_factory=time.time)
    latency_ms  : float = 0.0

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "TradeResult":
        return cls(
            success    = bool(data.get("success", False)),
            ticket     = int(data.get("ticket", 0)),
            fill_price = float(data.get("fill_price", 0.0)),
            error_code = int(data.get("error_code", 0)),
            error_msg  = str(data.get("error_msg", "")),
            account_id = str(data.get("account_id", "")),
        )


@dataclass
class AccountSnapshot:
    """Snapshot ya account kutoka EA."""
    account_id  : str
    login       : int
    balance     : float
    equity      : float
    margin      : float
    free_margin : float
    margin_level: float
    leverage    : int
    currency    : str
    is_demo     : bool
    server      : str
    timestamp   : float = field(default_factory=time.time)

    @classmethod
    def from_dict(cls, d: Dict, account_id: str) -> "AccountSnapshot":
        return cls(
            account_id  = account_id,
            login       = int(d.get("login", 0)),
            balance     = float(d.get("balance", 0)),
            equity      = float(d.get("equity", 0)),
            margin      = float(d.get("margin", 0)),
            free_margin = float(d.get("free_margin", 0)),
            margin_level= float(d.get("margin_level", 0)),
            leverage    = int(d.get("leverage", 0)),
            currency    = str(d.get("currency", "USD")),
            is_demo     = bool(d.get("is_demo", True)),
            server      = str(d.get("server", "")),
        )


# =============================================================================
# SEHEMU 3 ║ SINGLE ACCOUNT BRIDGE
# =============================================================================

class AccountBridge:
    """
    Bridge moja ya ZeroMQ kwa account moja (Exness MT5, Deriv MT5, au Deriv MT4).

    Kila bridge ina:
    - PULL socket  : Kupokea data (OHLCV, ticks) kutoka EA
    - PUSH socket  : Kutuma commands (BUY/SELL/CLOSE) kwa EA
    - PUB socket   : Broadcast signals kwa EA
    - REP socket   : Kujibu maswali (RPC) kutoka EA

    Thread safety: Kila socket ina thread yake.
    """

    def __init__(
        self,
        account_id      : str,
        ports           : Dict[str, int],
        host            : str = "localhost",
        on_tick         : Optional[Callable[[TickData], None]] = None,
        on_ohlcv        : Optional[Callable[[OHLCVBar], None]] = None,
        on_trade_event  : Optional[Callable[[Dict], None]] = None,
        on_heartbeat    : Optional[Callable[[Dict], None]] = None,
        on_error        : Optional[Callable[[str, Exception], None]] = None,
    ):
        self.account_id     = account_id
        self.ports          = ports
        self.host           = host
        self._on_tick       = on_tick
        self._on_ohlcv      = on_ohlcv
        self._on_trade_event= on_trade_event
        self._on_heartbeat  = on_heartbeat
        self._on_error      = on_error

        self._ctx           : Optional[zmq.Context] = None
        self._pull_sock     : Optional[zmq.Socket]  = None  # Kupokea data
        self._push_sock     : Optional[zmq.Socket]  = None  # Kutuma commands
        self._pub_sock      : Optional[zmq.Socket]  = None  # Broadcast
        self._rep_sock      : Optional[zmq.Socket]  = None  # RPC

        self._state         = BridgeState.STOPPED
        self._lock          = threading.RLock()
        self._cmd_queue     : queue.Queue = queue.Queue(maxsize=MAX_QUEUE_SIZE)
        self._result_queue  : queue.Queue = queue.Queue(maxsize=1000)
        self._pending_cmds  : Dict[str, TradeCommand] = {}

        # Threads
        self._recv_thread   : Optional[threading.Thread] = None
        self._send_thread   : Optional[threading.Thread] = None
        self._rpc_thread    : Optional[threading.Thread] = None
        self._hb_thread     : Optional[threading.Thread] = None
        self._running       = False

        # Stats
        self._stats: Dict[str, Any] = {
            "msgs_received" : 0,
            "msgs_sent"     : 0,
            "ticks_received": 0,
            "bars_received" : 0,
            "cmds_sent"     : 0,
            "cmds_ok"       : 0,
            "cmds_fail"     : 0,
            "errors"        : 0,
            "last_tick_time": 0.0,
            "last_bar_time" : 0.0,
            "uptime_start"  : 0.0,
            "reconnects"    : 0,
        }

        # Cache
        self._latest_ticks  : Dict[str, TickData] = {}
        self._latest_bars   : Dict[str, Dict[str, OHLCVBar]] = defaultdict(dict)
        self._account_snap  : Optional[AccountSnapshot] = None
        self._ea_connected  : bool = False
        self._last_hb_time  : float = 0.0

        logger.info("AccountBridge[%s] initialized — ports: %s", account_id, ports)

    # ─────────────────────────────────────────────────────────────────────────
    # START / STOP
    # ─────────────────────────────────────────────────────────────────────────

    def start(self) -> bool:
        """Anza bridge — fungua sockets na threads zote."""
        with self._lock:
            if self._running:
                logger.warning("[%s] Bridge tayari inafanya kazi", self.account_id)
                return True
            try:
                self._state = BridgeState.STARTING
                self._ctx   = zmq.Context.instance()

                # PULL socket — kupokea data kutoka EA
                self._pull_sock = self._ctx.socket(zmq.PULL)
                self._pull_sock.setsockopt(zmq.RCVTIMEO, SOCKET_TIMEOUT_MS)
                self._pull_sock.setsockopt(zmq.LINGER, 0)
                self._pull_sock.setsockopt(zmq.RCVHWM, MAX_QUEUE_SIZE)
                self._pull_sock.bind(f"tcp://*:{self.ports['data_in']}")
                logger.info("[%s] PULL socket imefungua port %d",
                            self.account_id, self.ports['data_in'])

                # PUSH socket — kutuma commands kwa EA
                self._push_sock = self._ctx.socket(zmq.PUSH)
                self._push_sock.setsockopt(zmq.SNDTIMEO, SOCKET_TIMEOUT_MS)
                self._push_sock.setsockopt(zmq.LINGER, 0)
                self._push_sock.setsockopt(zmq.SNDHWM, MAX_QUEUE_SIZE)
                self._push_sock.bind(f"tcp://*:{self.ports['cmd_out']}")
                logger.info("[%s] PUSH socket imefungua port %d",
                            self.account_id, self.ports['cmd_out'])

                # PUB socket — broadcast signals
                self._pub_sock = self._ctx.socket(zmq.PUB)
                self._pub_sock.setsockopt(zmq.LINGER, 0)
                self._pub_sock.setsockopt(zmq.SNDHWM, MAX_QUEUE_SIZE)
                self._pub_sock.bind(f"tcp://*:{self.ports['signal']}")
                logger.info("[%s] PUB socket imefungua port %d",
                            self.account_id, self.ports['signal'])

                # REP socket — RPC maswali
                self._rep_sock = self._ctx.socket(zmq.REP)
                self._rep_sock.setsockopt(zmq.RCVTIMEO, SOCKET_TIMEOUT_MS)
                self._rep_sock.setsockopt(zmq.LINGER, 0)
                self._rep_sock.bind(f"tcp://*:{self.ports['rpc']}")
                logger.info("[%s] REP socket imefungua port %d",
                            self.account_id, self.ports['rpc'])

                self._running = True
                self._state   = BridgeState.RUNNING
                self._stats["uptime_start"] = time.time()

                # Anza threads
                self._recv_thread = threading.Thread(
                    target=self._recv_loop, name=f"Bridge-Recv-{self.account_id}",
                    daemon=True)
                self._send_thread = threading.Thread(
                    target=self._send_loop, name=f"Bridge-Send-{self.account_id}",
                    daemon=True)
                self._rpc_thread = threading.Thread(
                    target=self._rpc_loop, name=f"Bridge-RPC-{self.account_id}",
                    daemon=True)
                self._hb_thread = threading.Thread(
                    target=self._heartbeat_loop, name=f"Bridge-HB-{self.account_id}",
                    daemon=True)

                for t in [self._recv_thread, self._send_thread,
                           self._rpc_thread, self._hb_thread]:
                    t.start()

                logger.info("✅ AccountBridge[%s] imeanza vizuri", self.account_id)
                return True

            except zmq.ZMQError as e:
                self._state = BridgeState.ERROR
                self._running = False
                logger.error("❌ [%s] ZMQ error wakati wa kuanza: %s",
                             self.account_id, e)
                self._cleanup_sockets()
                return False
            except Exception as e:
                self._state = BridgeState.ERROR
                self._running = False
                logger.error("❌ [%s] Error wakati wa kuanza: %s",
                             self.account_id, e)
                self._cleanup_sockets()
                return False

    def stop(self) -> None:
        """Simamisha bridge — funga sockets na threads zote."""
        logger.info("[%s] Inasimamishwa...", self.account_id)
        self._running = False
        self._state   = BridgeState.SHUTDOWN
        time.sleep(0.2)   # Ipe threads muda wa kumaliza
        self._cleanup_sockets()
        logger.info("[%s] Imesimama", self.account_id)

    def _cleanup_sockets(self) -> None:
        """Funga sockets zote kwa usalama."""
        for sock_name, sock in [
            ("PULL", self._pull_sock), ("PUSH", self._push_sock),
            ("PUB",  self._pub_sock),  ("REP",  self._rep_sock),
        ]:
            if sock:
                try:
                    sock.close(linger=0)
                except Exception:
                    pass
        self._pull_sock = self._push_sock = None
        self._pub_sock  = self._rep_sock  = None

    # ─────────────────────────────────────────────────────────────────────────
    # RECEIVE LOOP — EA → Python
    # ─────────────────────────────────────────────────────────────────────────

    def _recv_loop(self) -> None:
        """Thread inayopokea data kutoka EA kwa PULL socket."""
        logger.debug("[%s] Recv thread imeanza", self.account_id)
        while self._running:
            if not self._pull_sock:
                time.sleep(0.1)
                continue
            try:
                raw = self._pull_sock.recv_string(encoding=MSG_ENCODING)
                self._stats["msgs_received"] += 1
                self._process_incoming(raw)
            except zmq.Again:
                continue   # Timeout — kawaida, endelea
            except zmq.ZMQError as e:
                if self._running:
                    logger.error("[%s] PULL ZMQ error: %s", self.account_id, e)
                    self._stats["errors"] += 1
                    if self._on_error:
                        self._on_error(self.account_id, e)
                    time.sleep(0.5)
            except Exception as e:
                if self._running:
                    logger.error("[%s] PULL error: %s", self.account_id, e)
                    self._stats["errors"] += 1

    def _process_incoming(self, raw: str) -> None:
        """Changanua na usindikize ujumbe ulioingia kutoka EA."""
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            logger.warning("[%s] JSON parse error: %s | raw=%s",
                          self.account_id, e, raw[:100])
            return

        msg_type = str(data.get("type", "")).upper()

        if msg_type == MsgType.TICK.value:
            self._handle_tick(data)
        elif msg_type == MsgType.OHLCV.value:
            self._handle_ohlcv(data)
        elif msg_type == MsgType.HEARTBEAT.value:
            self._handle_heartbeat(data)
        elif msg_type == MsgType.TRADE_EVENT.value:
            self._handle_trade_event(data)
        elif msg_type == MsgType.ACCOUNT_INFO.value:
            self._handle_account_info(data)
        elif msg_type == MsgType.POSITION.value:
            self._handle_position(data)
        elif msg_type == MsgType.ERROR.value:
            self._handle_ea_error(data)
        elif msg_type == MsgType.STATUS.value:
            self._handle_status(data)
        else:
            logger.debug("[%s] Ujumbe wa aina isiyojulikana: %s",
                        self.account_id, msg_type)

    def _handle_tick(self, d: Dict) -> None:
        """Shughulikia tick data mpya."""
        try:
            sym = str(d.get("symbol", ""))
            if not sym:
                return

            # Hesabu spread kwa pips
            bid      = float(d.get("bid", 0))
            ask      = float(d.get("ask", 0))
            pip_size = self._get_pip_size(sym)
            spread_p = (ask - bid) / pip_size if pip_size > 0 else 0

            tick = TickData(
                symbol      = sym,
                bid         = bid,
                ask         = ask,
                last        = float(d.get("last", (bid + ask)/2)),
                volume      = int(d.get("volume", 0)),
                time        = float(d.get("time", time.time())),
                spread_pips = round(spread_p, 2),
                account_id  = self.account_id,
            )
            self._latest_ticks[sym] = tick
            self._stats["ticks_received"] += 1
            self._stats["last_tick_time"] = tick.time

            if self._on_tick:
                self._on_tick(tick)

        except Exception as e:
            logger.debug("[%s] Tick error: %s", self.account_id, e)

    def _handle_ohlcv(self, d: Dict) -> None:
        """Shughulikia bar mpya ya OHLCV."""
        try:
            sym = str(d.get("symbol", ""))
            tf  = str(d.get("timeframe", "M5"))
            if not sym:
                return

            bar = OHLCVBar(
                symbol    = sym,
                timeframe = tf,
                time      = float(d.get("time", 0)),
                open      = float(d.get("open", 0)),
                high      = float(d.get("high", 0)),
                low       = float(d.get("low",  0)),
                close     = float(d.get("close", 0)),
                volume    = int(d.get("volume", 0)),
                spread    = int(d.get("spread", 0)),
                account_id= self.account_id,
            )
            self._latest_bars[sym][tf] = bar
            self._stats["bars_received"] += 1
            self._stats["last_bar_time"] = bar.time

            if self._on_ohlcv:
                self._on_ohlcv(bar)

        except Exception as e:
            logger.debug("[%s] OHLCV error: %s", self.account_id, e)

    def _handle_heartbeat(self, d: Dict) -> None:
        """Pokea heartbeat kutoka EA — inamaanisha EA iko hai."""
        self._ea_connected = True
        self._last_hb_time = time.time()
        if self._on_heartbeat:
            self._on_heartbeat({**d, "account_id": self.account_id})

    def _handle_trade_event(self, d: Dict) -> None:
        """Pokea matokeo ya trade (open/close confirmation)."""
        ticket = int(d.get("ticket", 0))
        result = TradeResult.from_json(d)
        result.account_id = self.account_id

        # Hifadhi katika result queue
        try:
            self._result_queue.put_nowait(result)
        except queue.Full:
            pass

        if result.success:
            self._stats["cmds_ok"] += 1
            logger.info(
                "[%s] Trade EVENT: %s ticket=#%d fill=%.5f",
                self.account_id,
                d.get("action","?"),
                ticket,
                result.fill_price,
            )
        else:
            self._stats["cmds_fail"] += 1
            logger.warning(
                "[%s] Trade FAILED: code=%d msg=%s",
                self.account_id, result.error_code, result.error_msg
            )

        if self._on_trade_event:
            self._on_trade_event({**d, "account_id": self.account_id})

    def _handle_account_info(self, d: Dict) -> None:
        """Pokea na hifadhi account info."""
        try:
            self._account_snap = AccountSnapshot.from_dict(d, self.account_id)
            logger.debug(
                "[%s] Account: balance=%.2f equity=%.2f margin_level=%.1f%%",
                self.account_id,
                self._account_snap.balance,
                self._account_snap.equity,
                self._account_snap.margin_level,
            )
        except Exception as e:
            logger.debug("[%s] Account info error: %s", self.account_id, e)

    def _handle_position(self, d: Dict) -> None:
        """Pokea position update."""
        logger.debug("[%s] Position update: %s", self.account_id, d)

    def _handle_ea_error(self, d: Dict) -> None:
        """Pokea error kutoka EA."""
        code = int(d.get("code", 0))
        msg  = str(d.get("message", ""))
        logger.error("[%s] EA Error %d: %s", self.account_id, code, msg)
        self._stats["errors"] += 1
        if self._on_error:
            self._on_error(self.account_id,
                          RuntimeError(f"EA error {code}: {msg}"))

    def _handle_status(self, d: Dict) -> None:
        """Pokea status update kutoka EA."""
        connected = bool(d.get("connected", False))
        self._ea_connected = connected
        logger.debug("[%s] EA status: connected=%s", self.account_id, connected)

    # ─────────────────────────────────────────────────────────────────────────
    # SEND LOOP — Python → EA
    # ─────────────────────────────────────────────────────────────────────────

    def _send_loop(self) -> None:
        """Thread inayotuma commands kwa EA kwa PUSH socket."""
        logger.debug("[%s] Send thread imeanza", self.account_id)
        while self._running:
            try:
                cmd: TradeCommand = self._cmd_queue.get(timeout=0.1)
            except queue.Empty:
                continue

            if not self._push_sock:
                logger.warning("[%s] PUSH socket haipo — command imeachwa", self.account_id)
                self._stats["cmds_fail"] += 1
                continue

            try:
                t0  = time.perf_counter()
                msg = cmd.to_json()
                self._push_sock.send_string(msg, encoding=MSG_ENCODING)
                latency = (time.perf_counter() - t0) * 1000
                self._stats["msgs_sent"] += 1
                self._stats["cmds_sent"] += 1

                logger.info(
                    "[%s] CMD SENT: %s %s lot=%.3f sl=%.5f tp1=%.5f "
                    "score=%.1f conf=%.0f%% latency=%.2fms",
                    self.account_id, cmd.action, cmd.symbol,
                    cmd.lot, cmd.sl, cmd.tp1,
                    cmd.signal_score, cmd.confidence * 100,
                    latency,
                )
            except zmq.ZMQError as e:
                logger.error("[%s] Send ZMQ error: %s", self.account_id, e)
                self._stats["cmds_fail"] += 1
                if self._on_error:
                    self._on_error(self.account_id, e)
            except Exception as e:
                logger.error("[%s] Send error: %s", self.account_id, e)
                self._stats["cmds_fail"] += 1

    # ─────────────────────────────────────────────────────────────────────────
    # RPC LOOP — Request/Reply
    # ─────────────────────────────────────────────────────────────────────────

    def _rpc_loop(self) -> None:
        """Thread ya RPC — kujibu maswali kutoka EA."""
        logger.debug("[%s] RPC thread imeanza", self.account_id)
        while self._running:
            if not self._rep_sock:
                time.sleep(0.1)
                continue
            try:
                raw = self._rep_sock.recv_string(encoding=MSG_ENCODING)
                data = json.loads(raw)
                reply = self._handle_rpc(data)
                self._rep_sock.send_string(
                    json.dumps(reply), encoding=MSG_ENCODING
                )
            except zmq.Again:
                continue
            except zmq.ZMQError as e:
                if self._running:
                    logger.error("[%s] RPC ZMQ error: %s", self.account_id, e)
                    time.sleep(0.5)
            except Exception as e:
                if self._running:
                    logger.debug("[%s] RPC error: %s", self.account_id, e)

    def _handle_rpc(self, req: Dict) -> Dict:
        """Tekeleza RPC request na rudisha jibu."""
        method = str(req.get("method", "")).upper()

        if method == "PING":
            return {"status": "PONG", "account_id": self.account_id,
                    "time": time.time()}

        elif method == "GET_STATUS":
            return {
                "status"       : self._state.value,
                "ea_connected" : self._ea_connected,
                "account_id"   : self.account_id,
                "stats"        : self._stats,
                "uptime"       : time.time() - self._stats.get("uptime_start", time.time()),
            }

        elif method == "GET_TICK":
            sym  = req.get("symbol", "")
            tick = self._latest_ticks.get(sym)
            return tick.to_dict() if tick else {"error": f"Hakuna tick kwa {sym}"}

        elif method == "GET_ACCOUNT":
            if self._account_snap:
                return asdict(self._account_snap)
            return {"error": "Account info haipatikani bado"}

        elif method == "GET_STATS":
            return {"account_id": self.account_id, "stats": self._stats}

        else:
            return {"error": f"Method '{method}' haijulikani"}

    # ─────────────────────────────────────────────────────────────────────────
    # HEARTBEAT LOOP
    # ─────────────────────────────────────────────────────────────────────────

    def _heartbeat_loop(self) -> None:
        """Tuma ping kwa EA kila HEARTBEAT_INTERVAL sekunde."""
        logger.debug("[%s] Heartbeat thread imeanza", self.account_id)
        while self._running:
            time.sleep(HEARTBEAT_INTERVAL)
            if not self._running:
                break
            try:
                ping = json.dumps({
                    "type"      : "PING",
                    "account_id": self.account_id,
                    "time"      : time.time(),
                    "state"     : self._state.value,
                })
                if self._push_sock:
                    self._push_sock.send_string(ping, zmq.NOBLOCK)

                # Angalia kama EA bado iko hai
                if self._last_hb_time > 0:
                    stale = time.time() - self._last_hb_time
                    if stale > HEARTBEAT_INTERVAL * 3:
                        if self._ea_connected:
                            logger.warning(
                                "[%s] EA heartbeat imekuwa kimya kwa %.0fs",
                                self.account_id, stale
                            )
                            self._ea_connected = False

            except zmq.ZMQError:
                pass
            except Exception as e:
                logger.debug("[%s] Heartbeat error: %s", self.account_id, e)

    # ─────────────────────────────────────────────────────────────────────────
    # PUBLIC API — Kutumia kutoka Python
    # ─────────────────────────────────────────────────────────────────────────

    def send_command(self, cmd: TradeCommand) -> bool:
        """
        Tuma trade command kwa EA.

        Returns True kama command imewekwa kwenye queue vizuri.
        Matokeo halisi yatakuja baadaye kwa result queue.
        """
        ok, reason = cmd.validate()
        if not ok:
            logger.error("[%s] Command validation failed: %s", self.account_id, reason)
            return False

        try:
            self._cmd_queue.put_nowait(cmd)
            return True
        except queue.Full:
            logger.error("[%s] Command queue imejaa — command imeachwa", self.account_id)
            return False

    def send_buy(
        self, symbol: str, lot: float,
        sl: float, tp1: float,
        tp2: float = 0.0, tp3: float = 0.0,
        magic: int = 140001, comment: str = "NanoBot_BUY",
        entry: float = 0.0,
        score: float = 0.0, confidence: float = 0.65,
        timeframe: str = "H1", session: str = "",
    ) -> bool:
        """Tuma BUY command kwa EA."""
        cmd = TradeCommand(
            action      = "BUY",
            symbol      = symbol,
            lot         = lot,
            entry_price = entry,
            sl          = sl,
            tp1         = tp1,
            tp2         = tp2,
            tp3         = tp3,
            magic       = magic,
            comment     = comment[:31],
            account_id  = self.account_id,
            signal_score= score,
            confidence  = confidence,
            timeframe   = timeframe,
            session     = session,
        )
        return self.send_command(cmd)

    def send_sell(
        self, symbol: str, lot: float,
        sl: float, tp1: float,
        tp2: float = 0.0, tp3: float = 0.0,
        magic: int = 140001, comment: str = "NanoBot_SELL",
        entry: float = 0.0,
        score: float = 0.0, confidence: float = 0.65,
        timeframe: str = "H1", session: str = "",
    ) -> bool:
        """Tuma SELL command kwa EA."""
        cmd = TradeCommand(
            action      = "SELL",
            symbol      = symbol,
            lot         = lot,
            entry_price = entry,
            sl          = sl,
            tp1         = tp1,
            tp2         = tp2,
            tp3         = tp3,
            magic       = magic,
            comment     = comment[:31],
            account_id  = self.account_id,
            signal_score= score,
            confidence  = confidence,
            timeframe   = timeframe,
            session     = session,
        )
        return self.send_command(cmd)

    def send_close(self, symbol: str, ticket: int, lot: float = 0.0) -> bool:
        """Funga position kwa ticket."""
        cmd = TradeCommand(
            action     = "CLOSE",
            symbol     = symbol,
            ticket     = ticket,
            lot        = lot,
            account_id = self.account_id,
        )
        return self.send_command(cmd)

    def send_close_all(self, symbol: str = "") -> bool:
        """Funga positions zote (au kwa symbol maalum)."""
        cmd = TradeCommand(
            action     = "CLOSE_ALL",
            symbol     = symbol,
            account_id = self.account_id,
        )
        return self.send_command(cmd)

    def send_modify(
        self, ticket: int, symbol: str,
        new_sl: float = 0.0, new_tp: float = 0.0
    ) -> bool:
        """Badilisha SL/TP ya position iliyopo."""
        cmd = TradeCommand(
            action     = "MODIFY",
            symbol     = symbol,
            ticket     = ticket,
            sl         = new_sl,
            tp1        = new_tp,
            account_id = self.account_id,
        )
        return self.send_command(cmd)

    def broadcast_signal(self, signal_data: Dict) -> bool:
        """
        Broadcast signal kwa EA kupitia PUB socket.
        EA inaweza kusikiliza na kufanya kazi sambamba.
        """
        if not self._pub_sock:
            return False
        try:
            topic = f"SIGNAL:{signal_data.get('symbol','ALL')}"
            msg   = json.dumps({
                "topic"     : topic,
                "account_id": self.account_id,
                "time"      : time.time(),
                **signal_data,
            })
            self._pub_sock.send_string(
                f"{topic} {msg}", encoding=MSG_ENCODING, flags=zmq.NOBLOCK
            )
            return True
        except zmq.ZMQError as e:
            logger.debug("[%s] Broadcast error: %s", self.account_id, e)
            return False

    def request_account_info(self) -> bool:
        """Omba account info mpya kutoka EA."""
        cmd = TradeCommand(
            action     = "GET_ACCOUNT",
            symbol     = "",
            account_id = self.account_id,
        )
        return self.send_command(cmd)

    def request_positions(self) -> bool:
        """Omba orodha ya positions zilizo wazi."""
        cmd = TradeCommand(
            action     = "GET_POSITIONS",
            symbol     = "",
            account_id = self.account_id,
        )
        return self.send_command(cmd)

    def get_latest_tick(self, symbol: str) -> Optional[TickData]:
        """Pata tick ya mwisho ya symbol."""
        return self._latest_ticks.get(symbol)

    def get_latest_bar(self, symbol: str, timeframe: str = "M5") -> Optional[OHLCVBar]:
        """Pata bar ya mwisho ya symbol/timeframe."""
        return self._latest_bars.get(symbol, {}).get(timeframe)

    def get_account_snapshot(self) -> Optional[AccountSnapshot]:
        """Pata account snapshot ya mwisho."""
        return self._account_snap

    def wait_for_result(self, timeout: float = 10.0) -> Optional[TradeResult]:
        """Subiri matokeo ya command iliyotumwa hivi karibuni."""
        try:
            return self._result_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    @property
    def is_ea_connected(self) -> bool:
        """Angalia kama EA imeunganishwa."""
        return self._ea_connected and self._running

    @property
    def state(self) -> BridgeState:
        return self._state

    def get_stats(self) -> Dict[str, Any]:
        """Pata takwimu za bridge."""
        uptime = time.time() - self._stats.get("uptime_start", time.time())
        return {
            **self._stats,
            "account_id"   : self.account_id,
            "state"        : self._state.value,
            "ea_connected" : self._ea_connected,
            "uptime_sec"   : round(uptime, 1),
            "queue_size"   : self._cmd_queue.qsize(),
        }

    def _get_pip_size(self, symbol: str) -> float:
        """Pata pip size ya symbol."""
        if _CFG:
            try:
                return float(
                    cfg.ALL_SYMBOLS.get(symbol, {}).get("pip_size", 0.0001)
                )
            except Exception:
                pass
        pip_map = {
            "XAUUSDm": 0.10, "XAUUSD": 0.10,
            "BTCUSDm": 1.0,  "BTCUSD": 1.0,
            "USTECHm": 1.0,  "US30m":  1.0,
            "EURUSDm": 0.0001,"EURUSDm": 0.0001,
            "GBPUSDm": 0.0001,"GBPUSD":  0.0001,
            "USDJPYm": 0.01,  "USDJPY":  0.01,
            "Volatility 75 Index": 0.01,
            "Volatility 90 Index": 0.01,
            "Crash 500 Index": 1.0,
            "Boom 500 Index": 1.0,
            "Step Index": 0.10,
        }
        return pip_map.get(symbol, 0.0001)


# =============================================================================
# SEHEMU 4 ║ BRIDGE MANAGER — Multi-Account
# =============================================================================

class BridgeManager:
    """
    Msimamizi mkuu wa bridges zote — Exness MT5, Deriv MT5, Deriv MT4.

    Inaendesha bridges zote kwa wakati mmoja na kusambaza:
    - Data zinazoingia kwa AI engine
    - Commands za AI kwa broker sahihi
    - Arifa za Telegram kwa events muhimu

    MATUMIZI:
        mgr = BridgeManager()
        mgr.start()

        # Tuma signal kwa account
        mgr.buy("XAUUSDm",  0.01, sl=2390, tp1=2420, account_id="EXNESS_MT5")
        mgr.buy("XAUUSD",   0.01, sl=2390, tp1=2420, account_id="DERIV_MT5")
        mgr.buy_all("XAUUSD", 0.01, sl=2390, tp1=2420)  # Wote pamoja
    """

    def __init__(
        self,
        enabled_accounts : Optional[List[str]] = None,
        host             : str = "localhost",
        on_tick          : Optional[Callable[[TickData], None]] = None,
        on_ohlcv         : Optional[Callable[[OHLCVBar], None]] = None,
        on_trade_event   : Optional[Callable[[Dict], None]] = None,
        on_error         : Optional[Callable[[str, Exception], None]] = None,
    ):
        # Amua accounts kutumia
        if enabled_accounts is None:
            enabled_accounts = self._get_enabled_from_config()

        self._enabled    = enabled_accounts
        self._host       = host
        self._on_tick    = on_tick
        self._on_ohlcv   = on_ohlcv
        self._on_trade   = on_trade_event
        self._on_error   = on_error

        self._bridges    : Dict[str, AccountBridge] = {}
        self._lock       = threading.RLock()
        self._running    = False

        # Callback registrations
        self._tick_callbacks  : List[Callable] = []
        self._ohlcv_callbacks : List[Callable] = []
        self._trade_callbacks : List[Callable] = []

        # Stats
        self._global_stats: Dict[str, Any] = {
            "total_ticks"  : 0,
            "total_bars"   : 0,
            "total_cmds"   : 0,
            "start_time"   : 0.0,
        }

        logger.info(
            "BridgeManager initialized — accounts: %s",
            ", ".join(enabled_accounts)
        )

    @staticmethod
    def _get_enabled_from_config() -> List[str]:
        """Pata accounts zilizowezeshwa kutoka CONFIG."""
        accounts = []
        if _CFG:
            acct = getattr(cfg, "ACCOUNT", 0)
            mt5  = getattr(cfg, "MT5_ENABLED", True)
            mt4  = getattr(cfg, "MT4_ENABLED", False)

            if mt5:
                a0 = getattr(cfg, "ACCOUNT_0", {})
                a1 = getattr(cfg, "ACCOUNT_1", {})
                if acct in (0, 2) and a0.get("ENABLED", False):
                    accounts.append(AccountID.EXNESS_MT5.value)
                if acct in (1, 2) and a1.get("ENABLED", False):
                    accounts.append(AccountID.DERIV_MT5.value)
            if mt4:
                amt = getattr(cfg, "ACCOUNT_MT4", {})
                if amt.get("ENABLED", False):
                    accounts.append(AccountID.DERIV_MT4.value)

        if not accounts:
            accounts = [AccountID.EXNESS_MT5.value]
        return accounts

    # ─────────────────────────────────────────────────────────────────────────
    # START / STOP
    # ─────────────────────────────────────────────────────────────────────────

    def start(self) -> Dict[str, bool]:
        """
        Anza bridges zote zilizowezeshwa.

        Returns: dict ya account_id → success
        """
        results: Dict[str, bool] = {}
        self._global_stats["start_time"] = time.time()
        self._running = True

        for acct_id in self._enabled:
            ports = ACCOUNT_PORTS.get(acct_id)
            if not ports:
                logger.error("Ports kwa %s hazipatikani", acct_id)
                results[acct_id] = False
                continue

            bridge = AccountBridge(
                account_id    = acct_id,
                ports         = ports,
                host          = self._host,
                on_tick       = self._make_tick_handler(acct_id),
                on_ohlcv      = self._make_ohlcv_handler(acct_id),
                on_trade_event= self._make_trade_handler(acct_id),
                on_heartbeat  = self._make_hb_handler(acct_id),
                on_error      = self._make_error_handler(acct_id),
            )
            ok = bridge.start()
            if ok:
                with self._lock:
                    self._bridges[acct_id] = bridge
                logger.info("✅ Bridge[%s] imeanza", acct_id)
            else:
                logger.error("❌ Bridge[%s] imeshindwa kuanza", acct_id)
            results[acct_id] = ok

        total_ok = sum(1 for v in results.values() if v)
        logger.info(
            "BridgeManager: %d/%d bridges zimeanza vizuri",
            total_ok, len(self._enabled)
        )
        return results

    def stop(self) -> None:
        """Simamisha bridges zote."""
        self._running = False
        with self._lock:
            for acct_id, bridge in list(self._bridges.items()):
                logger.info("Inasimamisha Bridge[%s]...", acct_id)
                bridge.stop()
            self._bridges.clear()
        logger.info("BridgeManager imesimama")

    # ─────────────────────────────────────────────────────────────────────────
    # CALLBACK FACTORIES
    # ─────────────────────────────────────────────────────────────────────────

    def _make_tick_handler(self, acct_id: str) -> Callable:
        def handler(tick: TickData):
            self._global_stats["total_ticks"] += 1
            # Waita callbacks zote zilizosajiliwa
            for cb in self._tick_callbacks:
                try:
                    cb(tick)
                except Exception as e:
                    logger.debug("Tick callback error: %s", e)
            if self._on_tick:
                try: self._on_tick(tick)
                except Exception: pass
        return handler

    def _make_ohlcv_handler(self, acct_id: str) -> Callable:
        def handler(bar: OHLCVBar):
            self._global_stats["total_bars"] += 1
            for cb in self._ohlcv_callbacks:
                try:
                    cb(bar)
                except Exception as e:
                    logger.debug("OHLCV callback error: %s", e)
            if self._on_ohlcv:
                try: self._on_ohlcv(bar)
                except Exception: pass
        return handler

    def _make_trade_handler(self, acct_id: str) -> Callable:
        def handler(event: Dict):
            for cb in self._trade_callbacks:
                try:
                    cb(event)
                except Exception: pass
            if self._on_trade:
                try: self._on_trade(event)
                except Exception: pass
        return handler

    def _make_hb_handler(self, acct_id: str) -> Callable:
        def handler(d: Dict):
            logger.debug("Heartbeat from EA[%s]", acct_id)
        return handler

    def _make_error_handler(self, acct_id: str) -> Callable:
        def handler(acc: str, e: Exception):
            logger.error("Bridge error [%s]: %s", acc, e)
            if self._on_error:
                try: self._on_error(acc, e)
                except Exception: pass
        return handler

    # ─────────────────────────────────────────────────────────────────────────
    # CALLBACK REGISTRATION
    # ─────────────────────────────────────────────────────────────────────────

    def on_tick(self, fn: Callable[[TickData], None]) -> None:
        """Sajili callback kwa tick data mpya."""
        self._tick_callbacks.append(fn)

    def on_ohlcv(self, fn: Callable[[OHLCVBar], None]) -> None:
        """Sajili callback kwa bar mpya ya OHLCV."""
        self._ohlcv_callbacks.append(fn)

    def on_trade(self, fn: Callable[[Dict], None]) -> None:
        """Sajili callback kwa trade events."""
        self._trade_callbacks.append(fn)

    # ─────────────────────────────────────────────────────────────────────────
    # TRADE COMMANDS
    # ─────────────────────────────────────────────────────────────────────────

    def buy(
        self,
        symbol      : str,
        lot         : float,
        sl          : float,
        tp1         : float,
        tp2         : float = 0.0,
        tp3         : float = 0.0,
        magic       : int   = 140001,
        comment     : str   = "NanoBot_BUY",
        entry       : float = 0.0,
        score       : float = 0.0,
        confidence  : float = 0.65,
        timeframe   : str   = "H1",
        session     : str   = "",
        account_id  : Optional[str] = None,
    ) -> Dict[str, bool]:
        """
        Tuma BUY command kwa account moja au zote.

        account_id = None → tuma kwa account inayomiliki symbol
        account_id = "EXNESS_MT5" → tuma kwa Exness tu
        account_id = "ALL" → tuma kwa accounts zote
        """
        return self._send_direction(
            "BUY", symbol, lot, sl, tp1, tp2, tp3,
            magic, comment, entry, score, confidence,
            timeframe, session, account_id
        )

    def sell(
        self,
        symbol      : str,
        lot         : float,
        sl          : float,
        tp1         : float,
        tp2         : float = 0.0,
        tp3         : float = 0.0,
        magic       : int   = 140001,
        comment     : str   = "NanoBot_SELL",
        entry       : float = 0.0,
        score       : float = 0.0,
        confidence  : float = 0.65,
        timeframe   : str   = "H1",
        session     : str   = "",
        account_id  : Optional[str] = None,
    ) -> Dict[str, bool]:
        """Tuma SELL command."""
        return self._send_direction(
            "SELL", symbol, lot, sl, tp1, tp2, tp3,
            magic, comment, entry, score, confidence,
            timeframe, session, account_id
        )

    def _send_direction(
        self, action, symbol, lot, sl, tp1, tp2, tp3,
        magic, comment, entry, score, confidence,
        timeframe, session, account_id
    ) -> Dict[str, bool]:
        """Tuma direction (BUY/SELL) kwa account(s) sahihi."""
        results: Dict[str, bool] = {}
        targets = self._resolve_accounts(symbol, account_id)

        for acct_id in targets:
            bridge = self._bridges.get(acct_id)
            if not bridge:
                logger.warning("Bridge[%s] haipatikani", acct_id)
                results[acct_id] = False
                continue

            fn = bridge.send_buy if action == "BUY" else bridge.send_sell
            ok = fn(
                symbol=symbol, lot=lot, sl=sl, tp1=tp1,
                tp2=tp2, tp3=tp3, magic=magic, comment=comment,
                entry=entry, score=score, confidence=confidence,
                timeframe=timeframe, session=session,
            )
            results[acct_id] = ok
            if ok:
                self._global_stats["total_cmds"] += 1
                logger.info(
                    "📤 %s %s %s lot=%.3f → Bridge[%s]",
                    action, symbol, f"sl={sl:.2f} tp={tp1:.2f}",
                    lot, acct_id
                )

        return results

    def close(
        self,
        symbol    : str,
        ticket    : int,
        lot       : float = 0.0,
        account_id: Optional[str] = None,
    ) -> Dict[str, bool]:
        """Funga position kwa ticket."""
        results: Dict[str, bool] = {}
        targets = self._resolve_accounts(symbol, account_id)
        for acct_id in targets:
            bridge = self._bridges.get(acct_id)
            if bridge:
                results[acct_id] = bridge.send_close(symbol, ticket, lot)
        return results

    def close_all(
        self,
        symbol    : str = "",
        account_id: Optional[str] = None,
    ) -> Dict[str, bool]:
        """Funga positions zote."""
        results: Dict[str, bool] = {}
        targets = self._resolve_accounts(symbol or "", account_id)
        for acct_id in targets:
            bridge = self._bridges.get(acct_id)
            if bridge:
                results[acct_id] = bridge.send_close_all(symbol)
        return results

    def modify(
        self,
        ticket    : int,
        symbol    : str,
        new_sl    : float = 0.0,
        new_tp    : float = 0.0,
        account_id: Optional[str] = None,
    ) -> Dict[str, bool]:
        """Badilisha SL/TP ya position."""
        results: Dict[str, bool] = {}
        targets = self._resolve_accounts(symbol, account_id)
        for acct_id in targets:
            bridge = self._bridges.get(acct_id)
            if bridge:
                results[acct_id] = bridge.send_modify(ticket, symbol, new_sl, new_tp)
        return results

    def broadcast_signal(
        self, signal_data: Dict,
        account_id: Optional[str] = None
    ) -> None:
        """Broadcast signal kwa EA kupitia PUB socket."""
        targets = self._resolve_accounts(
            signal_data.get("symbol", ""), account_id
        )
        for acct_id in targets:
            bridge = self._bridges.get(acct_id)
            if bridge:
                bridge.broadcast_signal(signal_data)

    # ─────────────────────────────────────────────────────────────────────────
    # DATA ACCESS
    # ─────────────────────────────────────────────────────────────────────────

    def get_tick(
        self, symbol: str, account_id: Optional[str] = None
    ) -> Optional[TickData]:
        """Pata tick ya mwisho ya symbol."""
        targets = self._resolve_accounts(symbol, account_id)
        for acct_id in targets:
            bridge = self._bridges.get(acct_id)
            if bridge:
                tick = bridge.get_latest_tick(symbol)
                if tick:
                    return tick
        return None

    def get_bar(
        self, symbol: str, timeframe: str = "M5",
        account_id: Optional[str] = None
    ) -> Optional[OHLCVBar]:
        """Pata bar ya mwisho."""
        targets = self._resolve_accounts(symbol, account_id)
        for acct_id in targets:
            bridge = self._bridges.get(acct_id)
            if bridge:
                bar = bridge.get_latest_bar(symbol, timeframe)
                if bar:
                    return bar
        return None

    def get_account(
        self, account_id: Optional[str] = None
    ) -> Optional[AccountSnapshot]:
        """Pata account snapshot."""
        targets = (
            [account_id] if account_id
            else list(self._bridges.keys())
        )
        for acct_id in targets:
            bridge = self._bridges.get(acct_id)
            if bridge:
                snap = bridge.get_account_snapshot()
                if snap:
                    return snap
        return None

    def is_ea_connected(self, account_id: Optional[str] = None) -> Dict[str, bool]:
        """Angalia kama EA imeunganishwa kwa kila account."""
        if account_id:
            bridge = self._bridges.get(account_id)
            return {account_id: bridge.is_ea_connected if bridge else False}
        return {
            acct_id: bridge.is_ea_connected
            for acct_id, bridge in self._bridges.items()
        }

    # ─────────────────────────────────────────────────────────────────────────
    # HELPER METHODS
    # ─────────────────────────────────────────────────────────────────────────

    def _resolve_accounts(
        self, symbol: str, account_id: Optional[str]
    ) -> List[str]:
        """
        Amua ni accounts zipi zinazopaswa kupokea command.

        Kanuni:
        - account_id="ALL"        → accounts zote
        - account_id maalum       → account hiyo tu
        - account_id=None         → angalia CONFIG kwa broker sahihi
        """
        if account_id == "ALL":
            return list(self._bridges.keys())

        if account_id and account_id in self._bridges:
            return [account_id]

        # Auto-detect kutoka symbol au CONFIG
        if _CFG:
            broker = getattr(cfg, "get_broker_for_symbol", lambda s: "")(symbol)
            mapping = {
                "EXNESS": AccountID.EXNESS_MT5.value,
                "DERIV" : AccountID.DERIV_MT5.value,
            }
            auto_id = mapping.get(broker, "")
            if auto_id and auto_id in self._bridges:
                return [auto_id]

        # Fallback: tuma kwa account ya kwanza iliyopo
        with self._lock:
            keys = list(self._bridges.keys())
        return keys[:1] if keys else []

    def get_all_stats(self) -> Dict[str, Any]:
        """Pata takwimu za bridges zote."""
        uptime = time.time() - self._global_stats.get("start_time", time.time())
        return {
            "global" : {
                **self._global_stats,
                "uptime_sec": round(uptime, 1),
                "bridges_running": len(self._bridges),
            },
            "bridges": {
                acct_id: bridge.get_stats()
                for acct_id, bridge in self._bridges.items()
            },
        }

    def print_status(self) -> None:
        """Chapisha hali ya bridges zote."""
        print("\n" + "═" * 64)
        print("  🌉 NANOBOT BRIDGE STATUS")
        print("═" * 64)
        stats = self.get_all_stats()
        g = stats["global"]
        print(f"  Uptime        : {g['uptime_sec']:.0f}s")
        print(f"  Bridges       : {g['bridges_running']}")
        print(f"  Total ticks   : {g['total_ticks']:,}")
        print(f"  Total bars    : {g['total_bars']:,}")
        print(f"  Total commands: {g['total_cmds']:,}")
        print()
        for acct_id, bstats in stats["bridges"].items():
            conn = "✅ Connected" if bstats.get("ea_connected") else "❌ Disconnected"
            print(f"  ── {acct_id} ──")
            print(f"    EA          : {conn}")
            print(f"    State       : {bstats.get('state','?')}")
            print(f"    Ticks in    : {bstats.get('ticks_received',0):,}")
            print(f"    Bars in     : {bstats.get('bars_received',0):,}")
            print(f"    Commands out: {bstats.get('cmds_sent',0):,}")
            print(f"    Success     : {bstats.get('cmds_ok',0):,}")
            print(f"    Failed      : {bstats.get('cmds_fail',0):,}")
            print(f"    Errors      : {bstats.get('errors',0):,}")
        print("═" * 64 + "\n")


# =============================================================================
# SEHEMU 5 ║ GLOBAL INSTANCE NA CONVENIENCE FUNCTIONS
# =============================================================================

# Global BridgeManager instance
_bridge_manager: Optional[BridgeManager] = None

def get_bridge_manager() -> Optional[BridgeManager]:
    """Pata global BridgeManager instance."""
    return _bridge_manager

def init_bridge(
    enabled_accounts : Optional[List[str]] = None,
    host             : str = "localhost",
    on_tick          : Optional[Callable] = None,
    on_ohlcv         : Optional[Callable] = None,
    on_trade_event   : Optional[Callable] = None,
    on_error         : Optional[Callable] = None,
) -> BridgeManager:
    """
    Unda na anza BridgeManager mpya.

    MATUMIZI:
        from BRIDGE_SERVER import init_bridge

        # Anza bridge
        mgr = init_bridge()

        # Sajili callbacks
        @mgr.on_tick
        def handle_tick(tick):
            print(f"Tick: {tick.symbol} bid={tick.bid}")

        # Tuma signals
        mgr.buy("XAUUSDm", 0.01, sl=2390, tp1=2420, score=75.0, confidence=0.78)
    """
    global _bridge_manager
    _bridge_manager = BridgeManager(
        enabled_accounts = enabled_accounts,
        host             = host,
        on_tick          = on_tick,
        on_ohlcv         = on_ohlcv,
        on_trade_event   = on_trade_event,
        on_error         = on_error,
    )
    results = _bridge_manager.start()
    for acct, ok in results.items():
        if not ok:
            logger.warning("Bridge[%s] haikuanza vizuri", acct)
    return _bridge_manager


def shutdown_bridge() -> None:
    """Simamisha global BridgeManager."""
    global _bridge_manager
    if _bridge_manager:
        _bridge_manager.stop()
        _bridge_manager = None


# =============================================================================
# SEHEMU 6 ║ DEMO / TEST
# =============================================================================

def _run_demo() -> None:
    """
    Demo ya BridgeServer — inaonyesha jinsi inavyofanya kazi.
    Unaweza kuitumia kujaribu socket connections kabla ya kuunganisha EA.
    """
    import signal as _sig

    print("╔══════════════════════════════════════════════════════════════╗")
    print("║  🌉 NANOBOT AI BRIDGE SERVER — Demo Mode                     ║")
    print("╚══════════════════════════════════════════════════════════════╝\n")

    # Counter za demo
    tick_count = {"n": 0}
    bar_count  = {"n": 0}

    def on_tick(tick: TickData):
        tick_count["n"] += 1
        if tick_count["n"] % 10 == 0:
            print(f"  📊 Tick #{tick_count['n']:4d}: {tick.symbol:20s} "
                  f"bid={tick.bid:.5f} ask={tick.ask:.5f} "
                  f"spread={tick.spread_pips:.1f}p [{tick.account_id}]")

    def on_ohlcv(bar: OHLCVBar):
        bar_count["n"] += 1
        icon = "🟢" if bar.is_bullish else "🔴"
        print(f"  {icon} Bar #{bar_count['n']:3d}: {bar.symbol:20s} "
              f"[{bar.timeframe}] O={bar.open:.5f} H={bar.high:.5f} "
              f"L={bar.low:.5f} C={bar.close:.5f} [{bar.account_id}]")

    def on_trade(event: Dict):
        action = event.get("action", "?")
        symbol = event.get("symbol", "?")
        ticket = event.get("ticket", 0)
        ok     = event.get("success", False)
        icon   = "✅" if ok else "❌"
        print(f"  {icon} Trade: {action} {symbol} ticket=#{ticket} [{event.get('account_id','?')}]")

    def on_error(acct: str, e: Exception):
        print(f"  ❌ Error [{acct}]: {e}")

    # Anza bridge
    print("  Inaanzisha bridge...\n")
    mgr = init_bridge(
        on_tick        = on_tick,
        on_ohlcv       = on_ohlcv,
        on_trade_event = on_trade,
        on_error       = on_error,
    )

    # Onyesha ports zinazotumika
    print("  Ports zinazosikilizwa:")
    for acct_id in mgr._enabled:
        ports = ACCOUNT_PORTS.get(acct_id, {})
        print(f"\n  Account: {acct_id}")
        print(f"    Data In  (EA→Python): TCP localhost:{ports.get('data_in',0)}")
        print(f"    Cmd Out  (Python→EA): TCP localhost:{ports.get('cmd_out',0)}")
        print(f"    Signal   (Broadcast): TCP localhost:{ports.get('signal',0)}")
        print(f"    RPC      (Query):     TCP localhost:{ports.get('rpc',0)}")

    print(f"\n  ✅ Bridge iko tayari — inasubiri EA connection...")
    print(f"  ℹ️  Weka EA Robot kwenye MT5 na uunganishe kwa ports hapo juu")
    print(f"  ℹ️  Bonyeza Ctrl+C kusimamisha\n")

    # Shutdown handler
    def shutdown(sig, frame):
        print("\n\n  Inasimamishwa...")
        shutdown_bridge()
        mgr.print_status()
        print("  Kwaheri! 👋\n")
        exit(0)

    _sig.signal(_sig.SIGINT, shutdown)
    _sig.signal(_sig.SIGTERM, shutdown)

    # Loop ya kudumu
    last_status = time.time()
    try:
        while True:
            time.sleep(1)
            # Print status kila dakika
            if time.time() - last_status >= 60:
                mgr.print_status()
                last_status = time.time()
    except KeyboardInterrupt:
        shutdown(None, None)


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]

    if not args or args[0] == "demo":
        _run_demo()

    elif args[0] == "test-send":
        # Jaribu kutuma command bila EA (kwa testing)
        print("Inaanzisha test bridge...")
        mgr = init_bridge()
        time.sleep(1)

        print("Inatuma BUY test command...")
        result = mgr.buy(
            symbol="XAUUSDm", lot=0.01,
            sl=2390.0, tp1=2420.0, tp2=2440.0, tp3=2460.0,
            magic=140001, comment="NanoBot_TEST",
            score=78.5, confidence=0.82,
            timeframe="H1", session="NY_LONDON_OVL",
        )
        print(f"Result: {result}")

        time.sleep(1)
        mgr.print_status()
        shutdown_bridge()

    elif args[0] == "status":
        mgr = init_bridge()
        time.sleep(2)
        mgr.print_status()
        shutdown_bridge()

    else:
        print("MATUMIZI:")
        print("  python BRIDGE_SERVER.py demo")
        print("  python BRIDGE_SERVER.py test-send")
        print("  python BRIDGE_SERVER.py status")
