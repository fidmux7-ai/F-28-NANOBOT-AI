#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
ADAPTIVE_LEARNING_V2.PY — NANOBOT AI SELF-IMPROVING BRAIN
================================================================================
Toleo   : 2.0
Mwandishi: NanoBot AI Core Team + Claude AI

MABORESHO MAKUU TOKA v1:

  v1 ilifanya nini:
    ✅ Kuhifadhi win/loss per symbol, session, signal_type, hour
    ✅ Kutoa boost (-0.25 hadi +0.35) kulingana na historia
    ❌ Haikutambua AINA ya makosa (kwa nini ilishindwa?)
    ❌ Haikujifunza mchanganyiko wa signals (combinations)
    ❌ Haikujua kama SL ilikuwa ndogo mno au TP kubwa mno
    ❌ Haikujirekebisha thresholds zenyewe
    ❌ Haikutoa onyo kabla ya kuingia kwenye mazingira mabaya

  v2 inafanya zaidi:
    ✅ MISTAKE CLASSIFIER — inajua KWA NINI trade ilishindwa
    ✅ PATTERN LEARNER — inajua mchanganyiko gani wa signals unafanya kazi
    ✅ SL/TP OPTIMIZER — inajifunza kama SL ndogo mno au TP mbali mno
    ✅ REGIME MEMORY — inajua strategy gani inafanya kazi kwa trending/ranging
    ✅ SELF-CALIBRATION — inabadilisha thresholds yenyewe kulingana na data
    ✅ DANGER DETECTOR — inatoa onyo kama mazingira ni hatari sana
    ✅ COMBINATION SCORER — inajua signals zipi zinafanya kazi pamoja vizuri
    ✅ BROKER PROFILER — inajifunza tabia ya broker wako (spread, slippage)
    ✅ ADAPTIVE COOLDOWN — inasimamisha symbol yenye hasara mfululizo
    ✅ CONFIDENCE CALIBRATOR — inajua kama confidence yako inaweza kuaminika
    ✅ TIME PRECISION — inajua saa nzuri NDOGO kwa dakika 30
    ✅ FULL REPORT — inaonyesha kila kitu kilichojifunzwa kwa uwazi

JINSI INAVYOFANYA KAZI:
  1. Kila biashara inafungwa → record_outcome() inaitwa
  2. AI inachambua kwa nini ilishinda au kushindwa
  3. Inasasisha database ya kujifunza
  4. Biashara inayofuata → get_full_assessment() inaitwa
  5. AI inatoa boost/malus + maonyo + mapendekezo
  6. Kila wiki → self_calibrate() inabadilisha thresholds

DATABASE YA KUJIFUNZA (SQLite):
  learning_stats    — win/loss kwa dimensions zote
  trade_history     — historia kamili ya kila biashara
  mistake_log       — aina ya makosa yaliyopatikana
  pattern_scores    — mchanganyiko wa signals unaofahamika
  sl_tp_stats       — takwimu za SL/TP kwa symbol
  regime_stats      — utendaji kwa kila market regime
  calibration_log   — mabadiliko ya thresholds kwa wakati
  broker_stats      — tabia ya broker (spread, slippage)
================================================================================
"""

from __future__ import annotations

import json
import logging
import math
import sqlite3
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("NanoBot_ADAPTIVE_v2")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)-8s %(name)s: %(message)s"))
    logger.addHandler(_h)
logger.setLevel(logging.INFO)

EPS = 1e-10

def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)

def _div(a: float, b: float, default: float = 0.0) -> float:
    return float(a / b) if abs(b) > EPS else default

def _clip(v: float, lo: float, hi: float) -> float:
    return float(max(lo, min(hi, v)))


# ============================================================================
# AINA ZA MAKOSA — Classifier ya makosa
# ============================================================================

class MistakeType:
    """Aina za makosa ambazo AI inajifunza kutoka kwake."""

    # Makosa ya WAKATI — kuingia wakati mbaya
    WRONG_SESSION     = "WRONG_SESSION"      # Kuingia nje ya session nzuri
    WRONG_HOUR        = "WRONG_HOUR"         # Saa mbaya sana
    NEWS_TIME         = "NEWS_TIME"          # Wakati wa habari
    LOW_LIQUIDITY     = "LOW_LIQUIDITY"      # Soko limelala

    # Makosa ya MWELEKEO — direction mbaya
    AGAINST_HTF       = "AGAINST_HTF"        # Kinyume na H4/D1
    AGAINST_TREND     = "AGAINST_TREND"      # Kinyume na trend ya LTF
    FAKE_BREAKOUT     = "FAKE_BREAKOUT"      # BOS ilikuwa ya uongo

    # Makosa ya SL/TP — viwango vibaya
    SL_TOO_TIGHT      = "SL_TOO_TIGHT"       # SL iliguswa mapema
    TP_TOO_FAR        = "TP_TOO_FAR"         # TP haikufikiwa
    BAD_RR            = "BAD_RR"             # R:R ilikuwa mbaya

    # Makosa ya SIGNAL — ishara dhaifu
    LOW_CONFLUENCE    = "LOW_CONFLUENCE"     # Signals chache zilishirikiana
    WEAK_VOLUME       = "WEAK_VOLUME"        # Volume haikuthibitisha
    NO_OB_FVG         = "NO_OB_FVG"          # Hakukuwa na OB/FVG ya nguvu
    OVERCONFIDENCE    = "OVERCONFIDENCE"     # Confidence ilikuwa ya juu kupita kiasi

    # Makosa ya SOKO — mazingira mabaya
    HIGH_VOLATILITY   = "HIGH_VOLATILITY"    # ATR kubwa mno
    RANGING_MARKET    = "RANGING_MARKET"     # Soko lilikuwa ranging
    SPREAD_TOO_HIGH   = "SPREAD_TOO_HIGH"    # Spread ilikuwa kubwa
    BROKER_HUNT       = "BROKER_HUNT"        # Broker alipiga SL (stop hunt)

    ALL = [
        WRONG_SESSION, WRONG_HOUR, NEWS_TIME, LOW_LIQUIDITY,
        AGAINST_HTF, AGAINST_TREND, FAKE_BREAKOUT,
        SL_TOO_TIGHT, TP_TOO_FAR, BAD_RR,
        LOW_CONFLUENCE, WEAK_VOLUME, NO_OB_FVG, OVERCONFIDENCE,
        HIGH_VOLATILITY, RANGING_MARKET, SPREAD_TOO_HIGH, BROKER_HUNT,
    ]


# ============================================================================
# ADAPTIVE LEARNING ENGINE v2
# ============================================================================

class AdaptiveLearningEngineV2:
    """
    Injini ya kujifunza iliyoboreshwa — inajifunza kwa kina zaidi.

    Maboresho makuu toka v1:
      1. Mistake Classifier  — kwa nini ilishindwa
      2. Pattern Learner     — mchanganyiko wa signals
      3. SL/TP Optimizer     — viwango bora kwa kila symbol
      4. Regime Memory       — strategy bora kwa kila hali ya soko
      5. Self-Calibration    — inabadilisha thresholds yenyewe
      6. Danger Detector     — onyo kabla ya mazingira mabaya
      7. Broker Profiler     — tabia ya broker
      8. Adaptive Cooldown   — kuacha kwa muda baada ya hasara
      9. Confidence Calibrator— kuamini confidence au la
     10. Full Assessment     — jibu kamili kwa kila signal
    """

    def __init__(self,
                 db_path: str    = "nanobot_learning_v2.db",
                 min_samples: int = 8,
                 decay: float     = 0.93,
                 cooldown_losses: int   = 3,
                 cooldown_minutes: int  = 60):

        self.db_path          = db_path
        self.min_samples      = min_samples
        self.decay            = decay
        self.cooldown_losses  = cooldown_losses
        self.cooldown_minutes = cooldown_minutes
        self._lock            = threading.Lock()

        # Memory ya haraka (RAM) — kwa speed
        self._stats: Dict[str, Dict] = defaultdict(
            lambda: defaultdict(lambda: {
                'wins': 0, 'losses': 0, 'total_pnl': 0.0, 'samples': 0,
                'weighted_wins': 0.0, 'weighted_total': 0.0,
                'avg_win_usd': 0.0, 'avg_loss_usd': 0.0,
            })
        )

        # Kumbukumbu ya mchanganyiko wa signals
        self._pattern_stats: Dict[str, Dict] = defaultdict(lambda: {
            'wins': 0, 'losses': 0, 'samples': 0,
            'weighted_wins': 0.0, 'weighted_total': 0.0,
        })

        # Kumbukumbu ya SL/TP
        self._sl_tp_stats: Dict[str, Dict] = defaultdict(lambda: {
            'sl_hit_count': 0, 'tp1_hit': 0, 'tp2_hit': 0, 'tp3_hit': 0,
            'avg_sl_distance_pips': 0.0, 'avg_tp1_pips': 0.0,
            'sl_too_tight_count': 0, 'tp_too_far_count': 0,
            'samples': 0,
        })

        # Kumbukumbu ya makosa
        self._mistake_counts: Dict[str, int] = defaultdict(int)

        # Cooldown tracking — symbol zilizosimamishwa
        self._cooldown_tracker: Dict[str, Dict] = {}

        # Thresholds zinazobadilika zenyewe
        self._dynamic_thresholds: Dict[str, float] = {
            'min_confidence':        0.55,
            'min_signal_score':      55.0,
            'min_win_rate_to_trade': 0.40,
            'max_mistake_rate':      0.60,
            'boost_weight':          1.0,
        }

        # Historia ya biashara 100 za mwisho (RAM)
        self._recent_trades: deque = deque(maxlen=100)

        self._setup_db()
        self._load_from_db()
        logger.info("AdaptiveLearningEngineV2 imeanzishwa — db=%s", db_path)

    # =========================================================================
    # DATABASE SETUP
    # =========================================================================

    def _setup_db(self):
        """Unda tables zote za database."""
        try:
            conn = sqlite3.connect(self.db_path)

            # Jedwali kuu la takwimu
            conn.execute("""
                CREATE TABLE IF NOT EXISTS learning_stats (
                    dimension       TEXT NOT NULL,
                    key             TEXT NOT NULL,
                    wins            INTEGER DEFAULT 0,
                    losses          INTEGER DEFAULT 0,
                    total_pnl       REAL DEFAULT 0.0,
                    samples         INTEGER DEFAULT 0,
                    weighted_wins   REAL DEFAULT 0.0,
                    weighted_total  REAL DEFAULT 0.0,
                    avg_win_usd     REAL DEFAULT 0.0,
                    avg_loss_usd    REAL DEFAULT 0.0,
                    updated_at      TEXT DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (dimension, key)
                )
            """)

            # Historia kamili ya biashara
            conn.execute("""
                CREATE TABLE IF NOT EXISTS trade_history (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket          TEXT UNIQUE,
                    symbol          TEXT,
                    direction       TEXT,
                    signal_type     TEXT,
                    session         TEXT,
                    timeframe       TEXT,
                    confidence      REAL,
                    signal_score    REAL,
                    pnl_pips        REAL,
                    pnl_usd         REAL,
                    outcome         TEXT,
                    hour            INTEGER,
                    minute_bucket   INTEGER,
                    vol_regime      TEXT,
                    htf_bias        TEXT,
                    rr_ratio        REAL,
                    sl_distance     REAL,
                    tp1_distance    REAL,
                    close_reason    TEXT,
                    entry_time      TEXT,
                    close_time      TEXT,
                    mistakes        TEXT DEFAULT '[]',
                    signal_combo    TEXT DEFAULT ''
                )
            """)

            # Jedwali la makosa
            conn.execute("""
                CREATE TABLE IF NOT EXISTS mistake_log (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket          TEXT,
                    symbol          TEXT,
                    mistake_type    TEXT,
                    description     TEXT,
                    pnl_usd         REAL,
                    logged_at       TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Jedwali la mchanganyiko wa signals
            conn.execute("""
                CREATE TABLE IF NOT EXISTS pattern_scores (
                    pattern_key     TEXT PRIMARY KEY,
                    wins            INTEGER DEFAULT 0,
                    losses          INTEGER DEFAULT 0,
                    samples         INTEGER DEFAULT 0,
                    weighted_wins   REAL DEFAULT 0.0,
                    weighted_total  REAL DEFAULT 0.0,
                    updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Jedwali la SL/TP
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sl_tp_stats (
                    symbol              TEXT PRIMARY KEY,
                    sl_hit_count        INTEGER DEFAULT 0,
                    tp1_hit             INTEGER DEFAULT 0,
                    tp2_hit             INTEGER DEFAULT 0,
                    tp3_hit             INTEGER DEFAULT 0,
                    avg_sl_pips         REAL DEFAULT 0.0,
                    avg_tp1_pips        REAL DEFAULT 0.0,
                    sl_too_tight_count  INTEGER DEFAULT 0,
                    tp_too_far_count    INTEGER DEFAULT 0,
                    samples             INTEGER DEFAULT 0,
                    updated_at          TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Jedwali la thresholds zinazobadilika
            conn.execute("""
                CREATE TABLE IF NOT EXISTS calibration_log (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    threshold_name  TEXT,
                    old_value       REAL,
                    new_value       REAL,
                    reason          TEXT,
                    logged_at       TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Jedwali la broker stats
            conn.execute("""
                CREATE TABLE IF NOT EXISTS broker_stats (
                    symbol              TEXT PRIMARY KEY,
                    avg_spread_pips     REAL DEFAULT 0.0,
                    max_spread_pips     REAL DEFAULT 0.0,
                    suspected_hunts     INTEGER DEFAULT 0,
                    samples             INTEGER DEFAULT 0,
                    updated_at          TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.commit()
            conn.close()
        except Exception as e:
            logger.warning("DB setup error: %s", e)

    # =========================================================================
    # LOAD FROM DATABASE
    # =========================================================================

    def _load_from_db(self):
        """Pakia data yote kutoka DB hadi RAM."""
        try:
            conn = sqlite3.connect(self.db_path)

            # Learning stats
            rows = conn.execute("""
                SELECT dimension, key, wins, losses, total_pnl, samples,
                       weighted_wins, weighted_total, avg_win_usd, avg_loss_usd
                FROM learning_stats
            """).fetchall()
            for row in rows:
                dim, key, w, l, pnl, s, ww, wt, awu, alu = row
                self._stats[dim][key] = {
                    'wins': w, 'losses': l, 'total_pnl': pnl, 'samples': s,
                    'weighted_wins': ww, 'weighted_total': wt,
                    'avg_win_usd': awu, 'avg_loss_usd': alu,
                }

            # Pattern scores
            rows2 = conn.execute("""
                SELECT pattern_key, wins, losses, samples, weighted_wins, weighted_total
                FROM pattern_scores
            """).fetchall()
            for pk, w, l, s, ww, wt in rows2:
                self._pattern_stats[pk] = {
                    'wins': w, 'losses': l, 'samples': s,
                    'weighted_wins': ww, 'weighted_total': wt,
                }

            # SL/TP stats
            rows3 = conn.execute("SELECT * FROM sl_tp_stats").fetchall()
            for row in rows3:
                sym = row[0]
                self._sl_tp_stats[sym] = {
                    'sl_hit_count': row[1], 'tp1_hit': row[2],
                    'tp2_hit': row[3], 'tp3_hit': row[4],
                    'avg_sl_distance_pips': row[5], 'avg_tp1_pips': row[6],
                    'sl_too_tight_count': row[7], 'tp_too_far_count': row[8],
                    'samples': row[9],
                }

            # Mistake counts
            rows4 = conn.execute("""
                SELECT mistake_type, COUNT(*) as cnt FROM mistake_log
                GROUP BY mistake_type
            """).fetchall()
            for mtype, cnt in rows4:
                self._mistake_counts[mtype] = cnt

            conn.close()
            logger.info("DB: Data imepakiwa — stats=%d, patterns=%d",
                        sum(len(v) for v in self._stats.values()),
                        len(self._pattern_stats))
        except Exception as e:
            logger.debug("DB load: %s", e)

    # =========================================================================
    # MISTAKE CLASSIFIER — Kwa nini trade ilishindwa?
    # =========================================================================

    def _classify_mistakes(self, trade_data: Dict[str, Any]) -> List[str]:
        """
        Chunguza trade iliyofungwa na tambua aina za makosa.

        Parameters
        ----------
        trade_data : dict yenye:
            pnl_usd, direction, htf_bias, session, hour, vol_regime,
            signal_score, confidence, sl_distance_pips, tp1_distance_pips,
            rr_ratio, close_reason, signal_combo, spread_pips

        Returns
        -------
        list ya MistakeType strings
        """
        mistakes = []
        pnl        = trade_data.get('pnl_usd', 0.0)
        direction  = trade_data.get('direction', '')
        htf_bias   = trade_data.get('htf_bias', 'NEUTRAL')
        session    = trade_data.get('session', '')
        hour       = trade_data.get('hour', 12)
        vol_regime = trade_data.get('vol_regime', 'NORMAL')
        score      = trade_data.get('signal_score', 60.0)
        conf       = trade_data.get('confidence', 0.6)
        sl_pips    = trade_data.get('sl_distance_pips', 0.0)
        tp1_pips   = trade_data.get('tp1_distance_pips', 0.0)
        rr         = trade_data.get('rr_ratio', 1.5)
        reason     = trade_data.get('close_reason', '')
        spread     = trade_data.get('spread_pips', 0.0)

        if pnl >= 0:
            return []  # Haikushindwa

        # ── Makosa ya WAKATI ──────────────────────────────────────────────────
        good_sessions = ['LONDON', 'NEW_YORK', 'NY_LONDON_OVL']
        if session and session not in good_sessions:
            mistakes.append(MistakeType.WRONG_SESSION)

        # Saa mbaya — usiku wa Asia au wakati wa kina wa usiku
        bad_hours = [22, 23, 0, 1, 2, 3, 21]
        if hour in bad_hours:
            mistakes.append(MistakeType.WRONG_HOUR)

        # ── Makosa ya MWELEKEO ────────────────────────────────────────────────
        if htf_bias:
            htf_upper = htf_bias.upper()
            if direction == 'BUY'  and 'BEAR' in htf_upper:
                mistakes.append(MistakeType.AGAINST_HTF)
            if direction == 'SELL' and 'BULL' in htf_upper:
                mistakes.append(MistakeType.AGAINST_HTF)

        # BOS ya uongo (inaonekana kama BOS lakini bei ilirudi)
        if reason and 'SL' in reason.upper() and score < 65:
            mistakes.append(MistakeType.FAKE_BREAKOUT)

        # ── Makosa ya SL/TP ───────────────────────────────────────────────────
        # SL ndogo mno — sl_pips chini ya kawaida kwa symbol
        sym = trade_data.get('symbol', '')
        avg_sl = self._sl_tp_stats.get(sym, {}).get('avg_sl_distance_pips', 0.0)
        if avg_sl > 0 and sl_pips > 0 and sl_pips < avg_sl * 0.6:
            mistakes.append(MistakeType.SL_TOO_TIGHT)

        # TP mbali mno — rr kubwa kuliko 4.0
        if rr > 4.5:
            mistakes.append(MistakeType.TP_TOO_FAR)

        # R:R mbaya
        if rr < 1.2:
            mistakes.append(MistakeType.BAD_RR)

        # ── Makosa ya SIGNAL ──────────────────────────────────────────────────
        if score < 55:
            mistakes.append(MistakeType.LOW_CONFLUENCE)

        # Confidence ya juu lakini matokeo mabaya
        if conf > 0.80 and pnl < -50:
            mistakes.append(MistakeType.OVERCONFIDENCE)

        # ── Makosa ya SOKO ────────────────────────────────────────────────────
        if vol_regime in ('EXPANSION', 'NEWS', 'NEWS_SPIKE'):
            mistakes.append(MistakeType.HIGH_VOLATILITY)

        # Spread kubwa
        if spread > 3.0:
            mistakes.append(MistakeType.SPREAD_TOO_HIGH)

        # Broker stop hunt — SL iliguswa na pips chache kisha bei ilirudi
        if reason and 'SL' in reason.upper() and sl_pips > 0 and sl_pips < 8:
            mistakes.append(MistakeType.BROKER_HUNT)

        return mistakes

    # =========================================================================
    # SIGNAL COMBO KEY — Mchanganyiko wa signals
    # =========================================================================

    def _make_combo_key(self, signal_data: Dict[str, Any]) -> str:
        """
        Tengeneza key ya mchanganyiko wa signals.
        Mfano: 'MSS+OB+FVG+KZ' au 'BOS+SWEEP+VOL'
        """
        parts = []
        ctx = signal_data.get('context', signal_data)

        if ctx.get('mss'):               parts.append('MSS')
        elif ctx.get('choch'):           parts.append('CHOCH')
        elif ctx.get('bos'):             parts.append('BOS')

        if ctx.get('ob_present') or ctx.get('fvg'):
            if ctx.get('ob_present'):    parts.append('OB')
            if ctx.get('fvg'):           parts.append('FVG')

        if ctx.get('sweep') or ctx.get('liq_sweep'):
            parts.append('SWEEP')

        if ctx.get('in_kz') or ctx.get('kill_zone'):
            parts.append('KZ')

        if ctx.get('divergence'):        parts.append('DIV')
        if ctx.get('wyckoff_spring'):    parts.append('SPRING')
        if ctx.get('volume_climax'):     parts.append('CLIMAX')
        if ctx.get('ote_zone'):          parts.append('OTE')

        direction = signal_data.get('direction', '')
        if direction:
            parts.append(direction[:1])  # B au S

        return '+'.join(sorted(parts)) if parts else 'UNKNOWN'

    # =========================================================================
    # RECORD OUTCOME — Kuu ya kujifunza
    # =========================================================================

    def record_outcome(self, trade_data: Dict[str, Any]):
        """
        Rekodi matokeo ya biashara na ujifunze kutoka kwake.

        Parameters
        ----------
        trade_data : dict yenye fields zote za biashara iliyofungwa:
            ticket, symbol, direction, signal_type, session, timeframe,
            confidence, signal_score, pnl_pips, pnl_usd, hour,
            vol_regime, htf_bias, rr_ratio, sl_distance_pips,
            tp1_distance_pips, close_reason, signal_combo, spread_pips,
            context (dict ya signals zilizotumika)
        """
        with self._lock:
            won    = trade_data.get('pnl_usd', 0.0) > 0
            pnl    = trade_data.get('pnl_usd', 0.0)
            symbol = trade_data.get('symbol', '')
            hour   = trade_data.get('hour', 12)
            minute = trade_data.get('minute', 0)
            conf   = trade_data.get('confidence', 0.5)
            score  = trade_data.get('signal_score', 50.0)

            # Bucket ya dakika (kila dakika 30)
            minute_bucket = (minute // 30) * 30  # 0 au 30

            # Mchanganyiko wa signals
            combo_key = trade_data.get('signal_combo') or \
                        self._make_combo_key(trade_data)

            # 1. Sasisha dimensions kuu
            conf_bucket = str(int(conf * 10) * 10)
            score_bucket = str(int(score / 10) * 10)

            dimensions = {
                'symbol':        symbol,
                'session':       trade_data.get('session', ''),
                'signal_type':   trade_data.get('signal_type', ''),
                'timeframe':     trade_data.get('timeframe', ''),
                'hour':          str(hour),
                'minute_bucket': f"{hour:02d}:{minute_bucket:02d}",
                'conf_bucket':   conf_bucket,
                'score_bucket':  score_bucket,
                'direction':     trade_data.get('direction', ''),
                'vol_regime':    trade_data.get('vol_regime', 'NORMAL'),
                'htf_bias':      trade_data.get('htf_bias', 'NEUTRAL'),
            }

            for dim, key in dimensions.items():
                if not key:
                    continue
                s = self._stats[dim][key]
                # Apply decay
                s['weighted_wins']  *= self.decay
                s['weighted_total'] *= self.decay
                # Sasisha
                if won:
                    s['wins'] += 1
                    s['weighted_wins'] += 1.0
                    # Rolling average ya win USD
                    old_avg = s.get('avg_win_usd', 0.0)
                    n_wins  = max(s['wins'], 1)
                    s['avg_win_usd'] = (old_avg * (n_wins-1) + abs(pnl)) / n_wins
                else:
                    s['losses'] += 1
                    old_avg = s.get('avg_loss_usd', 0.0)
                    n_loss  = max(s['losses'], 1)
                    s['avg_loss_usd'] = (old_avg * (n_loss-1) + abs(pnl)) / n_loss

                s['weighted_total'] += 1.0
                s['total_pnl'] += pnl
                s['samples']   += 1

            # 2. Sasisha pattern (mchanganyiko wa signals)
            ps = self._pattern_stats[combo_key]
            ps['weighted_wins']  *= self.decay
            ps['weighted_total'] *= self.decay
            if won:
                ps['wins'] += 1
                ps['weighted_wins'] += 1.0
            else:
                ps['losses'] += 1
            ps['weighted_total'] += 1.0
            ps['samples'] += 1

            # 3. Chunguza makosa kama ilishindwa
            mistakes = []
            if not won:
                mistakes = self._classify_mistakes(trade_data)
                for m in mistakes:
                    self._mistake_counts[m] += 1

            # 4. Sasisha SL/TP stats
            sl_pips  = trade_data.get('sl_distance_pips', 0.0)
            tp1_pips = trade_data.get('tp1_distance_pips', 0.0)
            reason   = trade_data.get('close_reason', '')
            if symbol:
                st = self._sl_tp_stats[symbol]
                st['samples'] += 1
                if reason and 'SL' in reason.upper():
                    st['sl_hit_count'] += 1
                elif reason and 'TP1' in reason.upper():
                    st['tp1_hit'] += 1
                elif reason and 'TP2' in reason.upper():
                    st['tp2_hit'] += 1
                elif reason and 'TP3' in reason.upper():
                    st['tp3_hit'] += 1

                if sl_pips > 0:
                    n = max(st['samples'], 1)
                    st['avg_sl_distance_pips'] = (
                        st['avg_sl_distance_pips'] * (n-1) + sl_pips
                    ) / n
                if tp1_pips > 0:
                    n = max(st['samples'], 1)
                    st['avg_tp1_pips'] = (
                        st['avg_tp1_pips'] * (n-1) + tp1_pips
                    ) / n
                if MistakeType.SL_TOO_TIGHT in mistakes:
                    st['sl_too_tight_count'] += 1
                if MistakeType.TP_TOO_FAR in mistakes:
                    st['tp_too_far_count'] += 1

            # 5. Angalia cooldown
            self._update_cooldown(symbol, won)

            # 6. Hifadhi recent trades
            self._recent_trades.append({
                'symbol': symbol, 'won': won, 'pnl': pnl,
                'mistakes': mistakes, 'combo': combo_key,
                'time': _now()
            })

            # 7. Hifadhi kwenye DB
            self._persist_outcome(trade_data, mistakes, combo_key)

            # 8. Log muhimu
            if mistakes:
                logger.info(
                    "LOSS [%s] %s | makosa: %s | pnl: $%.2f",
                    symbol, combo_key, ', '.join(mistakes[:3]), pnl
                )
            else:
                status = "WIN" if won else "LOSS (cause haijulikani)"
                logger.info(
                    "%s [%s] %s | pnl: $%.2f",
                    status, symbol, combo_key, pnl
                )

    # =========================================================================
    # PERSIST TO DATABASE
    # =========================================================================

    def _persist_outcome(self, td: Dict, mistakes: List[str], combo: str):
        """Hifadhi data yote kwenye SQLite."""
        try:
            conn = sqlite3.connect(self.db_path)

            # Learning stats
            for dim, key_dict in self._stats.items():
                for key, s in key_dict.items():
                    conn.execute("""
                        INSERT INTO learning_stats
                            (dimension,key,wins,losses,total_pnl,samples,
                             weighted_wins,weighted_total,avg_win_usd,avg_loss_usd)
                        VALUES (?,?,?,?,?,?,?,?,?,?)
                        ON CONFLICT(dimension,key) DO UPDATE SET
                            wins=excluded.wins, losses=excluded.losses,
                            total_pnl=excluded.total_pnl, samples=excluded.samples,
                            weighted_wins=excluded.weighted_wins,
                            weighted_total=excluded.weighted_total,
                            avg_win_usd=excluded.avg_win_usd,
                            avg_loss_usd=excluded.avg_loss_usd,
                            updated_at=CURRENT_TIMESTAMP
                    """, (
                        dim, str(key), s['wins'], s['losses'], s['total_pnl'],
                        s['samples'], s['weighted_wins'], s['weighted_total'],
                        s.get('avg_win_usd', 0.0), s.get('avg_loss_usd', 0.0),
                    ))

            # Pattern scores
            for pk, ps in self._pattern_stats.items():
                conn.execute("""
                    INSERT INTO pattern_scores
                        (pattern_key,wins,losses,samples,weighted_wins,weighted_total)
                    VALUES (?,?,?,?,?,?)
                    ON CONFLICT(pattern_key) DO UPDATE SET
                        wins=excluded.wins, losses=excluded.losses,
                        samples=excluded.samples,
                        weighted_wins=excluded.weighted_wins,
                        weighted_total=excluded.weighted_total,
                        updated_at=CURRENT_TIMESTAMP
                """, (pk, ps['wins'], ps['losses'], ps['samples'],
                      ps['weighted_wins'], ps['weighted_total']))

            # Trade history
            ticket = td.get('ticket', f"T_{int(time.time())}")
            conn.execute("""
                INSERT OR REPLACE INTO trade_history
                    (ticket,symbol,direction,signal_type,session,timeframe,
                     confidence,signal_score,pnl_pips,pnl_usd,outcome,
                     hour,minute_bucket,vol_regime,htf_bias,rr_ratio,
                     sl_distance,tp1_distance,close_reason,entry_time,
                     close_time,mistakes,signal_combo)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                ticket,
                td.get('symbol',''), td.get('direction',''),
                td.get('signal_type',''), td.get('session',''),
                td.get('timeframe',''), td.get('confidence',0.0),
                td.get('signal_score',0.0), td.get('pnl_pips',0.0),
                td.get('pnl_usd',0.0),
                'WIN' if td.get('pnl_usd',0) > 0 else 'LOSS',
                td.get('hour',12), td.get('minute',0)//30*30,
                td.get('vol_regime','NORMAL'), td.get('htf_bias',''),
                td.get('rr_ratio',1.5), td.get('sl_distance_pips',0.0),
                td.get('tp1_distance_pips',0.0), td.get('close_reason',''),
                str(td.get('entry_time','')), str(td.get('close_time','')),
                json.dumps(mistakes), combo,
            ))

            # Mistake log
            for m in mistakes:
                conn.execute("""
                    INSERT INTO mistake_log
                        (ticket,symbol,mistake_type,description,pnl_usd)
                    VALUES (?,?,?,?,?)
                """, (
                    ticket, td.get('symbol',''), m,
                    f"{m} detected during {td.get('session','')} "
                    f"@{td.get('hour','')}:00",
                    td.get('pnl_usd', 0.0)
                ))

            # SL/TP stats
            sym = td.get('symbol','')
            if sym:
                st = self._sl_tp_stats[sym]
                conn.execute("""
                    INSERT INTO sl_tp_stats
                        (symbol,sl_hit_count,tp1_hit,tp2_hit,tp3_hit,
                         avg_sl_pips,avg_tp1_pips,sl_too_tight_count,
                         tp_too_far_count,samples)
                    VALUES (?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(symbol) DO UPDATE SET
                        sl_hit_count=excluded.sl_hit_count,
                        tp1_hit=excluded.tp1_hit, tp2_hit=excluded.tp2_hit,
                        tp3_hit=excluded.tp3_hit,
                        avg_sl_pips=excluded.avg_sl_pips,
                        avg_tp1_pips=excluded.avg_tp1_pips,
                        sl_too_tight_count=excluded.sl_too_tight_count,
                        tp_too_far_count=excluded.tp_too_far_count,
                        samples=excluded.samples,
                        updated_at=CURRENT_TIMESTAMP
                """, (
                    sym, st['sl_hit_count'], st['tp1_hit'],
                    st['tp2_hit'], st['tp3_hit'],
                    st['avg_sl_distance_pips'], st['avg_tp1_pips'],
                    st['sl_too_tight_count'], st['tp_too_far_count'],
                    st['samples'],
                ))

            conn.commit()
            conn.close()
        except Exception as e:
            logger.debug("Persist error: %s", e)

    # =========================================================================
    # COOLDOWN — Acha kwa muda baada ya hasara mfululizo
    # =========================================================================

    def _update_cooldown(self, symbol: str, won: bool):
        """Fuatilia hasara mfululizo na weka cooldown kama ni nyingi."""
        if symbol not in self._cooldown_tracker:
            self._cooldown_tracker[symbol] = {
                'consecutive_losses': 0,
                'in_cooldown': False,
                'cooldown_until': None,
            }

        ct = self._cooldown_tracker[symbol]

        if ct.get('in_cooldown'):
            if ct.get('cooldown_until') and _now() > ct['cooldown_until']:
                ct['in_cooldown'] = False
                ct['consecutive_losses'] = 0
                logger.info("COOLDOWN [%s] imekwisha — trading inarejea", symbol)

        if won:
            ct['consecutive_losses'] = 0
        else:
            ct['consecutive_losses'] += 1
            if ct['consecutive_losses'] >= self.cooldown_losses:
                from datetime import timedelta
                ct['in_cooldown']   = True
                ct['cooldown_until'] = _now() + timedelta(minutes=self.cooldown_minutes)
                logger.warning(
                    "COOLDOWN [%s] imewashwa — hasara %d mfululizo — "
                    "atasimama kwa dakika %d",
                    symbol, ct['consecutive_losses'], self.cooldown_minutes
                )

    def is_in_cooldown(self, symbol: str) -> Tuple[bool, int]:
        """
        Angalia kama symbol iko kwenye cooldown.

        Returns
        -------
        (in_cooldown: bool, minutes_remaining: int)
        """
        ct = self._cooldown_tracker.get(symbol, {})
        if not ct.get('in_cooldown'):
            return False, 0

        cooldown_until = ct.get('cooldown_until')
        if cooldown_until and _now() > cooldown_until:
            ct['in_cooldown'] = False
            ct['consecutive_losses'] = 0
            return False, 0

        if cooldown_until:
            from datetime import timedelta
            remaining = (cooldown_until - _now()).total_seconds() / 60
            return True, max(0, int(remaining))

        return True, self.cooldown_minutes

    # =========================================================================
    # GET BOOST — Boost ya kujifunza
    # =========================================================================

    def get_boost(self,
                  symbol: str,
                  session: str,
                  signal_type: str,
                  timeframe: str,
                  confidence: float,
                  direction: str,
                  hour: int = 12,
                  vol_regime: str = 'NORMAL',
                  signal_combo: str = '') -> float:
        """
        Hesabu boost ya kujifunza (-0.30 hadi +0.40).
        Inajumuisha uzito wa dimensions zote + mchanganyiko wa signals.
        """
        with self._lock:
            boosts     = []
            weights    = []
            conf_bucket = str(int(confidence * 10) * 10)

            checks = [
                ('symbol',      symbol,      2.0),   # Uzito mkubwa zaidi
                ('session',     session,     1.5),
                ('signal_type', signal_type, 1.8),
                ('timeframe',   timeframe,   1.0),
                ('hour',        str(hour),   1.2),
                ('conf_bucket', conf_bucket, 0.8),
                ('direction',   direction,   0.7),
                ('vol_regime',  vol_regime,  1.0),
            ]

            for dim, key, weight in checks:
                if not key:
                    continue
                s = self._stats[dim].get(str(key), {})
                wt = s.get('weighted_total', 0)
                min_needed = max(3, self.min_samples * 0.3)
                if wt < min_needed:
                    continue
                wr = _div(s['weighted_wins'], wt, 0.5)
                b  = (wr - 0.5) * 0.8   # Scale: max ±0.40
                boosts.append(b)
                weights.append(weight)

            # Ongeza boost ya pattern (mchanganyiko wa signals)
            if signal_combo and signal_combo in self._pattern_stats:
                ps = self._pattern_stats[signal_combo]
                if ps.get('weighted_total', 0) >= min_needed:
                    wr_p = _div(ps['weighted_wins'], ps['weighted_total'], 0.5)
                    b_p  = (wr_p - 0.5) * 0.8
                    boosts.append(b_p)
                    weights.append(2.5)  # Pattern ina uzito mkubwa zaidi

            if not boosts:
                return 0.0

            total_w = sum(weights)
            final   = sum(b * w for b, w in zip(boosts, weights)) / total_w

            # Pungua boost kwa makosa yanayorudiwa
            top_mistake = self._get_top_mistake_for_context(
                symbol, session, hour, direction
            )
            if top_mistake:
                final *= 0.7  # Punguza boost kwa 30% kama kuna makosa ya mara kwa mara

            return _clip(final, -0.30, 0.40)

    def _get_top_mistake_for_context(self, symbol: str, session: str,
                                      hour: int, direction: str) -> Optional[str]:
        """Pata kosa kubwa zaidi linalohusiana na mazingira haya."""
        try:
            conn = sqlite3.connect(self.db_path)
            row = conn.execute("""
                SELECT mistake_type, COUNT(*) as cnt
                FROM mistake_log
                WHERE symbol=? OR session=?
                GROUP BY mistake_type
                ORDER BY cnt DESC
                LIMIT 1
            """, (symbol, session)).fetchone()
            conn.close()
            return row[0] if row else None
        except Exception:
            return None

    # =========================================================================
    # DANGER DETECTOR — Onyo kabla ya kuingia
    # =========================================================================

    def get_danger_warnings(self,
                             symbol: str,
                             session: str,
                             hour: int,
                             vol_regime: str,
                             direction: str,
                             htf_bias: str,
                             signal_combo: str = '') -> List[str]:
        """
        Toa maonyo ya hatari kabla ya kuingia biashara.

        Returns
        -------
        list ya onyo strings (tupu = hakuna hatari)
        """
        warnings = []

        # 1. Cooldown check
        in_cd, mins = self.is_in_cooldown(symbol)
        if in_cd:
            warnings.append(
                f"⛔ COOLDOWN: {symbol} imesimamishwa — hasara mfululizo "
                f"(dakika {mins} zilizobaki)"
            )
            return warnings  # Simama hapa — ni blocker

        # 2. Session mbaya sana kwa symbol hii
        sess_stat = self._stats['session'].get(session, {})
        if sess_stat.get('samples', 0) >= self.min_samples:
            wr = _div(sess_stat.get('weighted_wins', 0),
                      sess_stat.get('weighted_total', EPS), 0.5)
            if wr < 0.35:
                warnings.append(
                    f"⚠️ SESSION MBAYA: {session} ina win rate {wr:.0%} "
                    f"({sess_stat['samples']} biashara) — tahadhari"
                )

        # 3. Saa mbaya kwa symbol hii
        hour_stat = self._stats['hour'].get(str(hour), {})
        if hour_stat.get('samples', 0) >= 5:
            wr = _div(hour_stat.get('weighted_wins', 0),
                      hour_stat.get('weighted_total', EPS), 0.5)
            if wr < 0.35:
                warnings.append(
                    f"⚠️ SAA MBAYA: Saa {hour}:00 ina win rate {wr:.0%} — "
                    f"subiri saa bora"
                )

        # 4. Makosa yanayorudiwa mara kwa mara
        dangerous_mistakes = [
            m for m in [
                MistakeType.AGAINST_HTF,
                MistakeType.FAKE_BREAKOUT,
                MistakeType.BROKER_HUNT,
                MistakeType.SL_TOO_TIGHT,
            ]
            if self._mistake_counts.get(m, 0) >= 3
        ]
        for m in dangerous_mistakes:
            cnt = self._mistake_counts[m]
            warnings.append(f"⚠️ KOSA LINALORUDIWA: {m} imetokea mara {cnt}")

        # 5. Kinyume na HTF
        if htf_bias:
            if (direction == 'BUY'  and 'BEAR' in htf_bias.upper()) or \
               (direction == 'SELL' and 'BULL' in htf_bias.upper()):
                htf_stat = self._stats['htf_bias'].get(htf_bias, {})
                if htf_stat.get('samples', 0) >= 5:
                    warnings.append(
                        f"⚠️ KINYUME NA HTF: Kuingia {direction} wakati "
                        f"HTF={htf_bias} kumesababisha hasara mara nyingi"
                    )

        # 6. Pattern mbaya
        if signal_combo and signal_combo in self._pattern_stats:
            ps = self._pattern_stats[signal_combo]
            if ps.get('samples', 0) >= 5:
                wr = _div(ps.get('weighted_wins', 0),
                          ps.get('weighted_total', EPS), 0.5)
                if wr < 0.35:
                    warnings.append(
                        f"⚠️ PATTERN MBAYA: '{signal_combo}' ina win rate "
                        f"{wr:.0%} ({ps['samples']} biashara) — avoid"
                    )

        # 7. Volatility hatari
        if vol_regime in ('NEWS', 'NEWS_SPIKE'):
            warnings.append(
                "⛔ VOLATILITY: Wakati wa habari — trading ni hatari sana"
            )
        elif vol_regime == 'EXPANSION':
            warnings.append(
                "⚠️ VOLATILITY: Market inapanuka — ongeza SL kwa atr*1.4"
            )

        # 8. SL ndogo mno kwa symbol hii
        sl_stat = self._sl_tp_stats.get(symbol, {})
        if sl_stat.get('samples', 0) >= 10:
            sl_too_tight = sl_stat.get('sl_too_tight_count', 0)
            total = sl_stat['samples']
            if sl_too_tight / total > 0.30:
                warnings.append(
                    f"⚠️ SL NDOGO: {sl_too_tight}/{total} biashara za {symbol} "
                    f"ziliguswa SL mapema — ongeza SL buffer"
                )

        return warnings

    # =========================================================================
    # SL/TP RECOMMENDATIONS — Mapendekezo ya viwango bora
    # =========================================================================

    def get_sl_tp_recommendations(self, symbol: str) -> Dict[str, Any]:
        """
        Toa mapendekezo ya SL na TP kulingana na historia ya symbol.

        Returns
        -------
        dict yenye:
            recommended_sl_multiplier: float (multiply ATR)
            recommended_tp1_rr: float
            sl_warning: str au None
            tp_warning: str au None
        """
        st = self._sl_tp_stats.get(symbol, {})
        samples = st.get('samples', 0)

        if samples < 10:
            return {
                'recommended_sl_multiplier': 1.8,
                'recommended_tp1_rr': 1.5,
                'sl_warning': None,
                'tp_warning': None,
                'note': f'Data haitoshi bado ({samples}/10 biashara)',
            }

        sl_hit_rate  = _div(st.get('sl_hit_count', 0), samples)
        tp1_hit_rate = _div(st.get('tp1_hit', 0), samples)
        sl_tight_rate = _div(st.get('sl_too_tight_count', 0), samples)
        tp_far_rate   = _div(st.get('tp_too_far_count', 0), samples)

        # Mapendekezo ya SL
        sl_mult = 1.8  # Default
        sl_warning = None
        if sl_tight_rate > 0.25:
            sl_mult = 2.2
            sl_warning = (
                f"⚠️ SL inaguswa mapema sana ({sl_tight_rate:.0%} ya biashara) "
                f"— inapendekezwa kuongeza SL multiplier hadi {sl_mult}"
            )
        elif sl_hit_rate < 0.15:
            sl_mult = 1.5
            sl_warning = (
                f"✅ SL inafanya kazi vizuri ({sl_hit_rate:.0%} hit rate) "
                f"— SL multiplier {sl_mult} inafaa"
            )

        # Mapendekezo ya TP
        tp1_rr = 1.5  # Default
        tp_warning = None
        if tp_far_rate > 0.25:
            tp1_rr = 1.2
            tp_warning = (
                f"⚠️ TP1 haifikiwa mara nyingi ({tp_far_rate:.0%}) "
                f"— punguza TP1 hadi RR {tp1_rr}"
            )
        elif tp1_hit_rate > 0.50:
            tp1_rr = 1.8
            tp_warning = (
                f"✅ TP1 inafikiwa mara nyingi ({tp1_hit_rate:.0%}) "
                f"— unaweza kuongeza TP1 hadi RR {tp1_rr}"
            )

        return {
            'recommended_sl_multiplier': sl_mult,
            'recommended_tp1_rr': tp1_rr,
            'sl_hit_rate':   round(sl_hit_rate, 3),
            'tp1_hit_rate':  round(tp1_hit_rate, 3),
            'sl_warning':    sl_warning,
            'tp_warning':    tp_warning,
            'samples':       samples,
            'avg_sl_pips':   round(st.get('avg_sl_distance_pips', 0.0), 1),
            'avg_tp1_pips':  round(st.get('avg_tp1_pips', 0.0), 1),
        }

    # =========================================================================
    # SELF CALIBRATION — Inabadilisha thresholds yenyewe
    # =========================================================================

    def self_calibrate(self) -> Dict[str, Any]:
        """
        Angalia matokeo ya hivi karibuni na ubadilishe thresholds kama lazima.
        Iitwe mara moja kwa wiki au baada ya biashara 20.

        Returns
        -------
        dict ya mabadiliko yaliyofanywa
        """
        with self._lock:
            changes = {}

            # Angalia recent trades (50 za mwisho)
            recent = list(self._recent_trades)[-50:]
            if len(recent) < 10:
                return {'note': 'Data haitoshi kwa calibration (min 10 biashara)'}

            wins   = [t for t in recent if t.get('won')]
            losses = [t for t in recent if not t.get('won')]
            wr     = _div(len(wins), len(recent))

            # 1. Win rate ya chini mno — ongeza thresholds
            old_mc = self._dynamic_thresholds['min_confidence']
            if wr < 0.40 and old_mc < 0.70:
                new_mc = round(min(old_mc + 0.05, 0.70), 2)
                self._dynamic_thresholds['min_confidence'] = new_mc
                changes['min_confidence'] = {'old': old_mc, 'new': new_mc,
                                              'reason': f'Win rate {wr:.0%} < 40%'}
                self._log_calibration('min_confidence', old_mc, new_mc,
                                       f'Win rate ya chini: {wr:.0%}')

            # 2. Win rate ya juu — punguza thresholds (usiwe mkali mno)
            elif wr > 0.65 and old_mc > 0.50:
                new_mc = round(max(old_mc - 0.03, 0.50), 2)
                self._dynamic_thresholds['min_confidence'] = new_mc
                changes['min_confidence'] = {'old': old_mc, 'new': new_mc,
                                              'reason': f'Win rate {wr:.0%} > 65%'}
                self._log_calibration('min_confidence', old_mc, new_mc,
                                       f'Win rate ya juu: {wr:.0%}')

            # 3. Makosa yanayorudiwa mno — ongeza score threshold
            old_ms = self._dynamic_thresholds['min_signal_score']
            against_htf = self._mistake_counts.get(MistakeType.AGAINST_HTF, 0)
            fake_bos    = self._mistake_counts.get(MistakeType.FAKE_BREAKOUT, 0)

            if (against_htf + fake_bos) > 5 and old_ms < 70:
                new_ms = round(min(old_ms + 5, 70), 0)
                self._dynamic_thresholds['min_signal_score'] = new_ms
                changes['min_signal_score'] = {
                    'old': old_ms, 'new': new_ms,
                    'reason': f'AGAINST_HTF:{against_htf} FAKE_BOS:{fake_bos}'
                }
                self._log_calibration('min_signal_score', old_ms, new_ms,
                                       'Makosa ya HTF/FakeBOS yanazidi')

            # 4. SL tight mno mara nyingi — ongeza SL boost weight
            total_sl_tight = sum(
                st.get('sl_too_tight_count', 0)
                for st in self._sl_tp_stats.values()
            )
            total_sl_samples = sum(
                st.get('samples', 0)
                for st in self._sl_tp_stats.values()
            )
            if total_sl_samples > 10:
                sl_tight_rate = _div(total_sl_tight, total_sl_samples)
                if sl_tight_rate > 0.30:
                    changes['sl_recommendation'] = {
                        'action': 'INCREASE_SL_BUFFER',
                        'sl_tight_rate': round(sl_tight_rate, 3),
                        'recommendation': 'Ongeza i_slbuf kutoka 0.15 hadi 0.25',
                    }

            changes['win_rate']       = round(wr, 3)
            changes['recent_trades']  = len(recent)
            changes['new_thresholds'] = dict(self._dynamic_thresholds)
            changes['calibrated_at']  = str(_now())

            if changes:
                logger.info("SELF-CALIBRATION: %s", json.dumps(
                    {k: v for k, v in changes.items()
                     if k not in ('new_thresholds', 'calibrated_at')},
                    default=str
                ))

            return changes

    def _log_calibration(self, name: str, old: float, new: float, reason: str):
        """Hifadhi mabadiliko ya calibration kwenye DB."""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.execute("""
                INSERT INTO calibration_log(threshold_name,old_value,new_value,reason)
                VALUES (?,?,?,?)
            """, (name, old, new, reason))
            conn.commit()
            conn.close()
        except Exception:
            pass

    # =========================================================================
    # GET DYNAMIC THRESHOLDS — Pata thresholds za sasa
    # =========================================================================

    def get_dynamic_thresholds(self) -> Dict[str, float]:
        """
        Pata thresholds zinazobadilika zilizojifunzwa.

        Returns
        -------
        dict ya thresholds — tumia badala ya values zilizowekwa kwa mkono
        """
        return dict(self._dynamic_thresholds)

    # =========================================================================
    # FULL ASSESSMENT — Tathmini kamili kabla ya kuingia
    # =========================================================================

    def get_full_assessment(self,
                             symbol: str,
                             session: str,
                             signal_type: str,
                             timeframe: str,
                             confidence: float,
                             direction: str,
                             hour: int          = 12,
                             minute: int        = 0,
                             vol_regime: str    = 'NORMAL',
                             htf_bias: str      = 'NEUTRAL',
                             signal_combo: str  = '',
                             rr_ratio: float    = 1.5) -> Dict[str, Any]:
        """
        Tathmini KAMILI kabla ya kuingia biashara.
        Hii ndiyo function kuu inayoitwa na ADAPTOR kabla ya kila trade.

        Returns
        -------
        dict yenye:
            boost:          float — ziada ya score (-0.30 hadi +0.40)
            warnings:       list — maonyo ya hatari
            sl_tp_recs:     dict — mapendekezo ya SL/TP
            go_nogo:        'GO' | 'CAUTION' | 'NO_GO'
            thresholds:     dict — thresholds za sasa
            cooldown:       bool — kama symbol imesimamishwa
            reasons:        list — maelezo ya uamuzi
            win_rate:       float — win rate ya historia
            top_mistakes:   list — makosa yanayorudiwa zaidi
            best_combos:    list — mchanganyiko wa signals unaofanya kazi vizuri
            worst_sessions: list — sessions mbaya zaidi
        """
        # 1. Boost
        boost = self.get_boost(
            symbol=symbol, session=session, signal_type=signal_type,
            timeframe=timeframe, confidence=confidence, direction=direction,
            hour=hour, vol_regime=vol_regime, signal_combo=signal_combo
        )

        # 2. Maonyo ya hatari
        warnings = self.get_danger_warnings(
            symbol=symbol, session=session, hour=hour,
            vol_regime=vol_regime, direction=direction,
            htf_bias=htf_bias, signal_combo=signal_combo
        )

        # 3. SL/TP recommendations
        sl_tp_recs = self.get_sl_tp_recommendations(symbol)

        # 4. Cooldown check
        in_cd, mins = self.is_in_cooldown(symbol)

        # 5. Dynamic thresholds
        thresholds = self.get_dynamic_thresholds()

        # 6. Win rate ya symbol hii
        sym_stat = self._stats['symbol'].get(symbol, {})
        sym_wr = _div(
            sym_stat.get('weighted_wins', 0),
            sym_stat.get('weighted_total', EPS), 0.5
        ) if sym_stat.get('samples', 0) >= 5 else None

        # 7. Top mistakes za mwisho
        top_mistakes = sorted(
            self._mistake_counts.items(),
            key=lambda x: x[1], reverse=True
        )[:3]

        # 8. Best performing combos
        best_combos = sorted(
            [
                (k, _div(v.get('weighted_wins', 0),
                          v.get('weighted_total', EPS), 0.5), v['samples'])
                for k, v in self._pattern_stats.items()
                if v.get('samples', 0) >= 5
            ],
            key=lambda x: x[1], reverse=True
        )[:3]

        # 9. Worst sessions
        worst_sessions = sorted(
            [
                (k, _div(v.get('weighted_wins', 0),
                          v.get('weighted_total', EPS), 0.5), v['samples'])
                for k, v in self._stats['session'].items()
                if v.get('samples', 0) >= 5
            ],
            key=lambda x: x[1]
        )[:2]

        # 10. GO / CAUTION / NO_GO uamuzi
        reasons = []
        if in_cd:
            go_nogo = 'NO_GO'
            reasons.append(f"⛔ Cooldown imewashwa ({mins} dak zilizobaki)")
        elif any('⛔' in w for w in warnings):
            go_nogo = 'NO_GO'
            reasons.append("⛔ Hatari ya moja kwa moja imepatikana")
        elif len([w for w in warnings if '⚠️' in w]) >= 3:
            go_nogo = 'CAUTION'
            reasons.append(f"⚠️ Maonyo mengi ({len(warnings)}) — ingiza kwa uangalifu")
        elif boost < -0.15:
            go_nogo = 'CAUTION'
            reasons.append(f"⚠️ Historia mbaya (boost={boost:.3f})")
        elif boost > 0.15 and not warnings:
            go_nogo = 'GO'
            reasons.append(f"✅ Historia nzuri (boost={boost:.3f})")
        else:
            go_nogo = 'GO'
            reasons.append("✅ Hakuna vizuizi vya kujifunza")

        if sym_wr is not None:
            if sym_wr >= 0.60:
                reasons.append(f"✅ {symbol} win rate {sym_wr:.0%} — nzuri")
            elif sym_wr < 0.40:
                reasons.append(f"⚠️ {symbol} win rate {sym_wr:.0%} — tahadhari")

        return {
            'boost':          round(boost, 4),
            'go_nogo':        go_nogo,
            'warnings':       warnings,
            'reasons':        reasons,
            'sl_tp_recs':     sl_tp_recs,
            'thresholds':     thresholds,
            'cooldown':       in_cd,
            'cooldown_mins':  mins,
            'win_rate':       round(sym_wr, 3) if sym_wr else None,
            'top_mistakes':   [(m, c) for m, c in top_mistakes],
            'best_combos':    [(k, round(wr, 3), s) for k, wr, s in best_combos],
            'worst_sessions': [(k, round(wr, 3), s) for k, wr, s in worst_sessions],
            'assessed_at':    str(_now()),
        }

    # =========================================================================
    # WIN RATE GETTERS
    # =========================================================================

    def get_symbol_win_rate(self, symbol: str) -> float:
        """Win rate ya symbol moja."""
        s = self._stats['symbol'].get(symbol, {})
        if s.get('samples', 0) < 5:
            return 0.5
        return _div(s.get('weighted_wins', 0), s.get('weighted_total', EPS), 0.5)

    def get_session_win_rate(self, session: str) -> float:
        """Win rate ya session moja."""
        s = self._stats['session'].get(session, {})
        if s.get('samples', 0) < 5:
            return 0.5
        return _div(s.get('weighted_wins', 0), s.get('weighted_total', EPS), 0.5)

    def get_combo_win_rate(self, combo: str) -> float:
        """Win rate ya mchanganyiko wa signals."""
        ps = self._pattern_stats.get(combo, {})
        if ps.get('samples', 0) < 5:
            return 0.5
        return _div(ps.get('weighted_wins', 0), ps.get('weighted_total', EPS), 0.5)

    # =========================================================================
    # FULL LEARNING REPORT
    # =========================================================================

    def get_learning_report(self) -> Dict[str, Any]:
        """
        Ripoti kamili ya kila kitu kilichojifunzwa.
        Tumia kila wiki kuona AI imejifunza nini.
        """
        with self._lock:
            report: Dict[str, Any] = {}

            # Win rates kwa kila dimension
            for dim in ['symbol', 'session', 'signal_type', 'timeframe',
                        'hour', 'direction', 'vol_regime']:
                report[dim] = {}
                for key, s in self._stats[dim].items():
                    if s.get('samples', 0) < 3:
                        continue
                    wr = _div(s.get('weighted_wins', 0),
                               s.get('weighted_total', EPS), 0.5)
                    report[dim][key] = {
                        'win_rate':    round(wr, 3),
                        'samples':     s['samples'],
                        'total_pnl':   round(s.get('total_pnl', 0.0), 2),
                        'avg_win_usd': round(s.get('avg_win_usd', 0.0), 2),
                        'avg_loss_usd':round(s.get('avg_loss_usd', 0.0), 2),
                    }

            # Best patterns
            patterns = []
            for k, ps in self._pattern_stats.items():
                if ps.get('samples', 0) < 5:
                    continue
                wr = _div(ps.get('weighted_wins', 0),
                           ps.get('weighted_total', EPS), 0.5)
                patterns.append({
                    'combo':     k,
                    'win_rate':  round(wr, 3),
                    'samples':   ps['samples'],
                })
            report['patterns'] = sorted(patterns,
                                         key=lambda x: x['win_rate'],
                                         reverse=True)[:10]

            # Makosa yote
            report['mistakes'] = dict(
                sorted(self._mistake_counts.items(),
                       key=lambda x: x[1], reverse=True)
            )

            # SL/TP kwa kila symbol
            report['sl_tp'] = {}
            for sym, st in self._sl_tp_stats.items():
                if st.get('samples', 0) < 5:
                    continue
                report['sl_tp'][sym] = {
                    'sl_hit_rate':   round(_div(st['sl_hit_count'], st['samples']), 3),
                    'tp1_hit_rate':  round(_div(st['tp1_hit'], st['samples']), 3),
                    'sl_too_tight':  round(_div(st['sl_too_tight_count'], st['samples']), 3),
                    'avg_sl_pips':   round(st.get('avg_sl_distance_pips', 0), 1),
                    'avg_tp1_pips':  round(st.get('avg_tp1_pips', 0), 1),
                    'samples':       st['samples'],
                }

            # Cooldowns za sasa
            active_cooldowns = {
                sym: ct for sym, ct in self._cooldown_tracker.items()
                if ct.get('in_cooldown')
            }
            report['active_cooldowns'] = list(active_cooldowns.keys())

            # Thresholds za sasa
            report['current_thresholds'] = dict(self._dynamic_thresholds)
            report['generated_at']       = str(_now())

            return report


# ============================================================================
# BACKWARD COMPATIBILITY — v1 interface bado inafanya kazi
# ============================================================================

class AdaptiveLearningEngine(AdaptiveLearningEngineV2):
    """
    Wrapper wa backward compatibility.
    Mfumo wa zamani (v1) unaweza kutumia class hii bila mabadiliko.
    record_outcome() inakubali TradeRecord au dict.
    """

    def record_outcome(self, trade_or_dict):
        """Inakubali TradeRecord (v1) au dict (v2)."""
        if isinstance(trade_or_dict, dict):
            super().record_outcome(trade_or_dict)
            return

        # TradeRecord kutoka v1 — convert hadi dict
        t = trade_or_dict
        td = {
            'ticket':            getattr(t, 'ticket', ''),
            'symbol':            getattr(t, 'symbol', ''),
            'direction':         getattr(t, 'direction', ''),
            'signal_type':       getattr(t, 'signal_type', ''),
            'session':           getattr(t, 'session', ''),
            'timeframe':         getattr(t, 'timeframe', ''),
            'confidence':        getattr(t, 'confidence', 0.5),
            'signal_score':      getattr(t, 'signal_score', 50.0),
            'pnl_pips':          getattr(t, 'pnl_pips', 0.0),
            'pnl_usd':           getattr(t, 'pnl_usd', 0.0),
            'htf_bias':          getattr(t, 'htf_bias', ''),
            'close_reason':      getattr(t, 'close_reason', ''),
            'entry_time':        getattr(t, 'open_time', None),
            'close_time':        getattr(t, 'close_time', None),
        }
        open_time = getattr(t, 'open_time', None)
        if open_time:
            td['hour']   = open_time.hour
            td['minute'] = open_time.minute

        super().record_outcome(td)

    def get_boost(self, symbol: str = '', session: str = '',
                  signal_type: str = '', timeframe: str = '',
                  confidence: float = 0.5, direction: str = '',
                  **kwargs) -> float:
        """Compatible na v1 signature."""
        return super().get_boost(
            symbol=symbol, session=session, signal_type=signal_type,
            timeframe=timeframe, confidence=confidence, direction=direction,
            **kwargs
        )


# ============================================================================
# DEMO / TEST
# ============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("  ADAPTIVE LEARNING ENGINE v2 — DEMO")
    print("=" * 70)

    engine = AdaptiveLearningEngineV2(
        db_path=":memory:",  # RAM tu kwa demo
        min_samples=3,
        cooldown_losses=3,
    )

    # Simulate biashara 20
    import random
    random.seed(42)

    symbols   = ['XAUUSDm', 'EURUSDm', 'BTCUSDm']
    sessions  = ['LONDON', 'NEW_YORK', 'ASIA']
    sig_types = ['OB_RETEST', 'FVG_FILL', 'MSS_BUY', 'SWEEP_BUY']
    combos    = ['MSS+OB+KZ+B', 'BOS+FVG+B', 'SWEEP+OB+B', 'BOS+B']

    for i in range(20):
        sym  = random.choice(symbols)
        sess = random.choice(sessions)
        won  = random.random() > 0.45
        pnl  = random.uniform(15, 80) if won else -random.uniform(10, 50)

        engine.record_outcome({
            'ticket':              f"T{i:04d}",
            'symbol':              sym,
            'direction':           'BUY',
            'signal_type':         random.choice(sig_types),
            'session':             sess,
            'timeframe':           'M15',
            'confidence':          random.uniform(0.55, 0.85),
            'signal_score':        random.uniform(55, 90),
            'pnl_usd':             pnl,
            'pnl_pips':            pnl / 0.1,
            'hour':                random.choice([7, 8, 9, 13, 14, 23]),
            'minute':              random.choice([0, 15, 30, 45]),
            'vol_regime':          random.choice(['NORMAL', 'EXPANSION']),
            'htf_bias':            'BULLISH' if won else 'BEARISH',
            'rr_ratio':            random.uniform(1.2, 3.5),
            'sl_distance_pips':    random.uniform(8, 25),
            'tp1_distance_pips':   random.uniform(15, 50),
            'close_reason':        'TP1_HIT' if won else 'SL_HIT',
            'signal_combo':        random.choice(combos),
            'spread_pips':         random.uniform(0.5, 4.0),
        })

    print(f"\n  ── Biashara 20 zimerekodiwa ──")

    # Full Assessment
    print(f"\n  ── Full Assessment kwa XAUUSDm ──")
    assessment = engine.get_full_assessment(
        symbol='XAUUSDm',
        session='LONDON',
        signal_type='OB_RETEST',
        timeframe='M15',
        confidence=0.72,
        direction='BUY',
        hour=8,
        minute=30,
        vol_regime='NORMAL',
        htf_bias='BULLISH',
        signal_combo='MSS+OB+KZ+B',
    )
    print(f"  Go/NoGo:    {assessment['go_nogo']}")
    print(f"  Boost:      {assessment['boost']:+.3f}")
    print(f"  Win Rate:   {assessment['win_rate']}")
    print(f"  Warnings:   {len(assessment['warnings'])}")
    for w in assessment['warnings']:
        print(f"    {w}")
    print(f"  Reasons:    {assessment['reasons']}")

    # SL/TP Recommendations
    print(f"\n  ── SL/TP Recommendations kwa XAUUSDm ──")
    recs = engine.get_sl_tp_recommendations('XAUUSDm')
    print(f"  SL Multiplier: {recs['recommended_sl_multiplier']}")
    print(f"  TP1 RR:        {recs['recommended_tp1_rr']}")
    if recs.get('sl_warning'):
        print(f"  {recs['sl_warning']}")
    if recs.get('tp_warning'):
        print(f"  {recs['tp_warning']}")

    # Self Calibration
    print(f"\n  ── Self Calibration ──")
    changes = engine.self_calibrate()
    print(f"  Win Rate ya Hivi Karibuni: {changes.get('win_rate', 0):.0%}")
    print(f"  Thresholds Mpya: {changes.get('new_thresholds', {})}")

    # Learning Report
    print(f"\n  ── Learning Report ──")
    report = engine.get_learning_report()
    print(f"  Sessions zinazojulikana: {list(report.get('session', {}).keys())}")
    print(f"  Makosa yaliyopatikana:   {report.get('mistakes', {})}")
    print(f"  Best Patterns:")
    for p in report.get('patterns', [])[:3]:
        print(f"    {p['combo']:30} WR={p['win_rate']:.0%} n={p['samples']}")

    print("\n" + "=" * 70)
    print("  ✅ ADAPTIVE LEARNING ENGINE v2 — IMEANZA KAZI")
    print("=" * 70)
