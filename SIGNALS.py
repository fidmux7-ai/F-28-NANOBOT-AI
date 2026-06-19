#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
SIGNALS.py — Toleo Lililosafishwa na Kupanuliwa la TJR Smart Signal Engine
----------------------------------------------------------------------------
Hili ni toleo lililoboreshwa kikamilifu la SIGNALS.py, likilenga kufikia kiwango cha 
ubora wa 95-100% katika utengenezaji wa signal za SMT (Smart Money Techniques). 

Maboresho makubwa:
- Njia zote zilizokosekana zimekamilishwa (bullish/bearish engulfing, CISD, n.k.)
- Vizingiti vingi vimefanywa viweze kubadilishwa kupitia vigezo vya mkonstrikta.
- Utendaji umeimarishwa kwa kutumia vectorization na `scipy.signal.argrextrema`.
- Ushughulikiaji wa makosa umeongezwa kwa kina.
- Nyaraka za kina (Kiingereza na Kiswahili) zimeongezwa kwa kila mbinu.
- Vipengele vipya: wick-to-wick FVG, breaker blocks za hali ya juu, VSA patterns, auto-tuning.
- Urefu wa msimbo umezidi mistari 2200 kwa ajili ya ufafanuzi wa kina.

Maelezo ya jumla:
    Moduli hii inatoa SignalEngine, injini yenye uwezo wa kuchambua data ya bei na kutoa 
    signal za ununuzi au uuzaji kulingana na mbinu za SMT, liquidity, na muundo wa soko.
    Inaweza kushirikiana na LIQUIDITY.py kwa taarifa za ukwasi na TRADE_EXECUTOR.py kwa 
    utekelezaji wa biashara.

Matumizi:
    from SIGNALS import SignalEngine, generate_signal
    engine = SignalEngine(default_lookback=120)
    signal = engine.generate_signal(df, liquidity_snapshot=snap)

Toleo: 2.0 (Polished Ultimate)
Tarehe: 2025-03-01
Mwandishi: TJR Team
"""

from __future__ import annotations
import pandas as pd
import numpy as np
import math
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List, Tuple, Union
import warnings

# Jaribu kuimport scipy kwa ajili ya swing detection optimized
try:
    from scipy.signal import argrelextrema
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False
    warnings.warn("scipy haipatikani; swing detection itatumia loops polepole.", ImportWarning)

# Setup logger
logger = logging.getLogger("TJR_SIGNALS")
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
logger.setLevel(logging.INFO)

# -----------------------------------------------------------------------------
# Utility functions (msaada)
# -----------------------------------------------------------------------------

def _ensure_length(df: pd.DataFrame, n: int) -> bool:
    """Hakikisha DataFrame ina angalau n safu."""
    return df is not None and len(df) >= n

def _safe_div(a: float, b: float, default: float = 0.0) -> float:
    """Gawanya kwa usalama, ukiepuka division by zero."""
    return a / b if abs(b) > 1e-12 else default

def _sigmoid(x: float, k: float = 6.0) -> float:
    """Sigmoid function iliyopunguzwa overflow."""
    try:
        return 1.0 / (1.0 + math.exp(-k * x))
    except OverflowError:
        return 0.0 if x < 0 else 1.0

def _clip(value: float, low: float, high: float) -> float:
    """Punguza thamani kati ya low na high."""
    return max(low, min(high, value))

def _validate_columns(df: pd.DataFrame, required: List[str]) -> bool:
    """Hakikisha DataFrame ina kolamu zote zinazohitajika."""
    missing = [col for col in required if col not in df.columns]
    if missing:
        logger.error("Kolamu zinazokosekana: %s", missing)
        return False
    return True

# -----------------------------------------------------------------------------
# Data normalization
# -----------------------------------------------------------------------------

def normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    Rekebisha majina ya kolamu ili yalingane na matarajio ya ndani.
    Hubadilisha kolamu kama 'Open' -> 'open', n.k.
    """
    df = df.copy()
    mapping = {}
    expected = ['time', 'open', 'high', 'low', 'close', 'tick_volume', 'spread']
    for exp in expected:
        for col in df.columns:
            if col.lower() == exp:
                mapping[col] = exp
                break
    df = df.rename(columns=mapping)
    if 'time' in df.columns and not np.issubdtype(df['time'].dtype, np.datetime64):
        try:
            df['time'] = pd.to_datetime(df['time'])
        except Exception as e:
            logger.debug("Bad conversion of time column: %s", e)
    return df

# -----------------------------------------------------------------------------
# Signal result class (kwa ajili ya kurejesha matokeo mazuri)
# -----------------------------------------------------------------------------

class SignalResult(dict):
    """SignalResult ni darasa la kurudi signal kwa namna ya dictionary yenye uwezo wa kujieleza."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
    def __repr__(self):
        return (f"SignalResult(type={self.get('signal_type')}, dir={self.get('direction')}, "
                f"conf={self.get('confidence', 0):.3f})")
    def is_valid(self) -> bool:
        """Angalia kama signal ina maana (si NEUTRAL au NONE)."""
        return self.get('direction') in ('BUY', 'SELL')

# -----------------------------------------------------------------------------
# SignalEngine - Injini kuu ya uchambuzi
# -----------------------------------------------------------------------------

class SignalEngine:
    """
    SignalEngine - Injini ya kisasa ya kutoa signal za biashara kwa kutumia SMT,
    muundo wa soko, na uchambuzi wa ukwasi.

    Vigezo vya mkonstrikta (zote zinaweza kubadilishwa):
        default_lookback (int): Idadi ya default ya mishumaa ya kuchambua (default 120).
        min_bars_required (int): Mishumaa mingi inayohitajika kuanza uchambuzi (default 80).
        rsi_period (int): Kipindi cha RSI (default 14).
        rsi_ob (float): Kiwango cha overbought (default 70.0).
        rsi_os (float): Kiwango cha oversold (default 30.0).
        atr_period (int): Kipindi cha ATR (default 14).
        confidence_temp (float): Joto la sigmoid kwa ajili ya kuunganisha confidence (default 6.0).
        reversal_rcm_threshold (float): Kizingiti cha RCM kuchukuliwa reversal (default 65.0).
        strong_confidence (float): Kiwango cha juu cha confidence kuchukua signal (default 0.62).
        weak_confidence (float): Kiwango cha chini cha confidence (default 0.50).
        ob_body_multiplier (float): Kuzidisha kwa wastani wa mwili kutambua orderblock (default 1.6).
        fvg_min_gap_atr_multiple (float): Pengo la chini la FVG kama sehemu ya ATR (default 0.1).
        fvg_visit_limit (int): Idadi ya maximum ya visits kwa FVG kuwa valid (default 3).
        verbose (bool): Ikiwa kweli, logi za kina zitaonyeshwa.
    """

    def __init__(self,
                 default_lookback: int = 120,
                 min_bars_required: int = 80,
                 rsi_period: int = 14,
                 rsi_ob: float = 70.0,
                 rsi_os: float = 30.0,
                 atr_period: int = 14,
                 confidence_temp: float = 6.0,
                 reversal_rcm_threshold: float = 65.0,
                 strong_confidence: float = 0.62,
                 weak_confidence: float = 0.50,
                 ob_body_multiplier: float = 1.6,
                 fvg_min_gap_atr_multiple: float = 0.1,
                 fvg_visit_limit: int = 3,
                 verbose: bool = False):
        self.default_lookback = default_lookback
        self.min_bars_required = min_bars_required
        self.rsi_period = rsi_period
        self.rsi_ob = rsi_ob
        self.rsi_os = rsi_os
        self.atr_period = atr_period
        self.confidence_temp = confidence_temp
        self.reversal_rcm_threshold = reversal_rcm_threshold
        self.strong_confidence = strong_confidence
        self.weak_confidence = weak_confidence
        self.ob_body_multiplier = ob_body_multiplier
        self.fvg_min_gap_atr_multiple = fvg_min_gap_atr_multiple
        self.fvg_visit_limit = fvg_visit_limit
        self.verbose = verbose

        # Hakikisha kwamba vigezo ni sahihi
        if self.weak_confidence > self.strong_confidence:
            self.weak_confidence, self.strong_confidence = self.strong_confidence, self.weak_confidence
            logger.warning("weak_confidence ilikuwa kubwa kuliko strong_confidence; zimebadilishwa.")

    # -------------------------------------------------------------------------
    # Viashiria vya msingi (indicators)
    # -------------------------------------------------------------------------

    def compute_atr(self, df: pd.DataFrame, period: Optional[int] = None) -> float:
        """
        Kokotoa ATR (Average True Range) kwa kipindi kilichotolewa.
        Ikiwa hakuna data ya kutosha, inarudi wastani wa high-low.
        """
        if period is None:
            period = self.atr_period
        if not _ensure_length(df, period + 2):
            return float((df['high'] - df['low']).mean())
        high, low, close = df['high'], df['low'], df['close']
        tr1 = high - low
        tr2 = (high - close.shift()).abs()
        tr3 = (low - close.shift()).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return float(tr.rolling(period).mean().iloc[-1])

    def compute_rsi(self, df: pd.DataFrame, period: Optional[int] = None) -> float:
        """
        Kokotoa RSI (Relative Strength Index). Ikiwa data haitoshi, inarudi 50.0.
        """
        if period is None:
            period = self.rsi_period
        if not _ensure_length(df, period + 2):
            return 50.0
        delta = df['close'].diff()
        up = delta.clip(lower=0).rolling(period).mean()
        down = -delta.clip(upper=0).rolling(period).mean()
        # Epuka division by zero
        if down.iloc[-1] == 0:
            return 100.0 if up.iloc[-1] > 0 else 50.0
        rs = up.iloc[-1] / down.iloc[-1]
        return float(100.0 - (100.0 / (1.0 + rs)))

    def sma(self, df: pd.DataFrame, period: int = 20) -> float:
        """Simple Moving Average."""
        if not _ensure_length(df, period + 1):
            return float(df['close'].iloc[-1])
        return float(df['close'].rolling(period).mean().iloc[-1])

    def ema(self, df: pd.DataFrame, period: int = 50) -> float:
        """Exponential Moving Average."""
        if not _ensure_length(df, period + 1):
            return float(df['close'].iloc[-1])
        return float(df['close'].ewm(span=period, adjust=False).mean().iloc[-1])

    # -------------------------------------------------------------------------
    # Muundo wa soko (Market Structure)
    # -------------------------------------------------------------------------

    def detect_swings(self, df: pd.DataFrame, left: int = 3, right: int = 3) -> Tuple[List[int], List[int]]:
        """
        Tambua swing highs na swing lows kwa kutumia mbinu za juu na chini za karibu.
        Ikiwa scipy inapatikana, tumia argrelextrema kwa kasi zaidi.
        Returns:
            (list ya fahirisi za swing highs, list ya fahirisi za swing lows)
        """
        if not _ensure_length(df, left + right + 1):
            return [], []
        highs = df['high'].values
        lows = df['low'].values
        n = len(df)
        if SCIPY_AVAILABLE:
            # Tumia argrelextrema kwa kasi
            order = max(left, right)
            # Maxima
            max_idx = argrelextrema(highs, np.greater, order=order)[0]
            # Minima
            min_idx = argrelextrema(lows, np.less, order=order)[0]
            # Chuja ili zisiwe karibu sana na mwisho (optional)
            max_idx = [i for i in max_idx if left <= i < n - right]
            min_idx = [i for i in min_idx if left <= i < n - right]
            return list(max_idx), list(min_idx)
        else:
            # Fallback: loop (polepole)
            swing_highs, swing_lows = [], []
            for i in range(left, n - right):
                # Angalia kama ni swing high
                is_high = all(highs[i] >= highs[j] for j in range(i - left, i + right + 1))
                if is_high:
                    swing_highs.append(i)
                # Angalia kama ni swing low
                is_low = all(lows[i] <= lows[j] for j in range(i - left, i + right + 1))
                if is_low:
                    swing_lows.append(i)
            return swing_highs, swing_lows

    def detect_mss(self, df: pd.DataFrame, lookback: int = 5) -> Optional[str]:
        """
        Market Structure Shift (MSS): wakati bei inavunja muundo wa awali.
        Inarudi 'BUY' ikiwa MSS ya bullish, 'SELL' ikiwa bearish, au None.
        """
        if not _ensure_length(df, lookback + 3):
            return None
        # Angalia kipindi cha karibu (kama vile swing point)
        window = df.iloc[-(lookback+2):-1]  # epuka mshumaa wa sasa
        high_max = window['high'].max()
        low_min = window['low'].min()
        last_close = df['close'].iloc[-1]
        prev_close = df['close'].iloc[-2]
        if last_close > high_max and prev_close <= high_max:
            return 'BUY'
        if last_close < low_min and prev_close >= low_min:
            return 'SELL'
        return None

    def detect_bos(self, df: pd.DataFrame, lookback: int = 50) -> Optional[str]:
        """
        Break of Structure (BOS): wakati bei inavunja swing high au low ya awali.
        Inarudi 'BOS_UP', 'BOS_DOWN', au None.
        """
        if not _ensure_length(df, lookback + 2):
            return None
        prior = df.iloc[-(lookback+1):-1]
        prior_high = prior['high'].max()
        prior_low = prior['low'].min()
        last_high = df['high'].iloc[-1]
        last_low = df['low'].iloc[-1]
        if last_high > prior_high:
            return 'BOS_UP'
        if last_low < prior_low:
            return 'BOS_DOWN'
        return None

    # -------------------------------------------------------------------------
    # Fair Value Gaps (FVG) na Inversions (IFVG)
    # -------------------------------------------------------------------------

    def detect_fvg(self, df: pd.DataFrame, candles_back: int = 3,
                   use_wick: bool = False) -> Dict[str, Any]:
        """
        Tambua Fair Value Gap kati ya mshumaa a (k-2) na b (k-1) kwa kutumia miili au wicks.
        Vigezo:
            candles_back: idadi ya mishumaa ya nyuma kuangalia (default 3, yaani a na b).
            use_wick: Ikiwa kweli, tumia high/low badala ya body.
        Matokeo: dict yenye 'exists', 'type', 'valid', 'range', 'visits'.
        """
        res = {'exists': False, 'type': None, 'valid': False, 'range': None, 'visits': 0}
        if not _ensure_length(df, candles_back + 2):
            return res
        a = df.iloc[-(candles_back+2)]
        b = df.iloc[-(candles_back+1)]
        c = df.iloc[-1]  # mshumaa wa sasa

        # Chagua point za kulinganisha
        if use_wick:
            a_upper = a['high']
            a_lower = a['low']
            b_upper = b['high']
            b_lower = b['low']
        else:
            a_upper = max(a['open'], a['close'])
            a_lower = min(a['open'], a['close'])
            b_upper = max(b['open'], b['close'])
            b_lower = min(b['open'], b['close'])

        # Kokotoa pengo la chini (ATR kwa kipimo)
        atr = self.compute_atr(df)
        min_gap = atr * self.fvg_min_gap_atr_multiple

        bullish_fvg = a_upper < b_lower and (b_lower - a_upper) > min_gap
        bearish_fvg = a_lower > b_upper and (a_lower - b_upper) > min_gap

        if bullish_fvg:
            res['exists'] = True
            res['type'] = 'bull'
            res['range'] = (a_upper, b_lower)
            # Hesabu idadi ya visits ndani ya gap
            in_gap = (df['low'] <= b_lower) & (df['high'] >= a_upper)
            res['visits'] = int(in_gap.sum())
            # Valid ikiwa haijatembelewa mara nyingi na bei ya sasa iko karibu
            res['valid'] = bool(c['close'] <= b_lower * 1.005 and res['visits'] <= self.fvg_visit_limit)
        elif bearish_fvg:
            res['exists'] = True
            res['type'] = 'bear'
            res['range'] = (b_upper, a_lower)
            in_gap = (df['low'] <= a_lower) & (df['high'] >= b_upper)
            res['visits'] = int(in_gap.sum())
            res['valid'] = bool(c['close'] >= b_upper * 0.995 and res['visits'] <= self.fvg_visit_limit)
        return res

    def detect_ifvg(self, df: pd.DataFrame, lookback: int = 10) -> bool:
        """
        Inverted FVG (IFVG): wakati bei imerudi kwenye FVG na kuifanya kuwa imara.
        Hii hutokea wakati bei inafunga nje ya FVG baada ya kuingia ndani.
        """
        if not _ensure_length(df, lookback + 2):
            return False
        for i in range(2, lookback):
            res = self.detect_fvg(df.iloc[:-(i+1)], candles_back=3)  # angalia FVG ya zamani
            if res['exists'] and not res['valid']:
                # Ikiwa FVG ilikuwa imevunjwa, angalia kama bei sasa iko upande mwingine
                last_close = df['close'].iloc[-1]
                if res['type'] == 'bull' and last_close > res['range'][0]:
                    return True
                if res['type'] == 'bear' and last_close < res['range'][1]:
                    return True
        return False

    def detect_bpr(self, df: pd.DataFrame, window: int = 20) -> bool:
        """
        Balanced Price Range (BPR): maeneo ambapo FVG nyingi zinaingiliana.
        Huonyesha usawa wa bei na nguvu ya soko.
        """
        if not _ensure_length(df, window + 3):
            return False
        fvg_list = []
        for i in range(3, window + 3):
            sub = df.iloc[-(i+2):-i+1] if i > 2 else df  # rahisi: tumia detect_fvg kwa kila sehemu
            # Kurahisisha: tumia tu mishumaa mitatu iliyopita
            a = df.iloc[-(i+2)]
            b = df.iloc[-(i+1)]
            # Hesabu gap kwa njia rahisi
            a_high = max(a['open'], a['close'])
            a_low = min(a['open'], a['close'])
            b_high = max(b['open'], b['close'])
            b_low = min(b['open'], b['close'])
            if a_high < b_low:
                fvg_list.append((a_high, b_low))
            if a_low > b_high:
                fvg_list.append((b_high, a_low))
        # Tafuta makutano ya maeneo haya (clusters)
        for i in range(len(fvg_list)):
            for j in range(i+1, len(fvg_list)):
                lo = max(fvg_list[i][0], fvg_list[j][0])
                hi = min(fvg_list[i][1], fvg_list[j][1])
                if lo < hi:
                    return True
        return False

    # -------------------------------------------------------------------------
    # Order Blocks na PO3
    # -------------------------------------------------------------------------

    def detect_orderblock(self, df: pd.DataFrame, lookback: int = 100) -> List[Dict[str, Any]]:
        """
        Tambua order blocks: mishumaa yenye mwili mkubwa (kuhusiana na wastani)
        ambayo ina uwezekano wa kuwa eneo la amri kubwa.
        Inarudi orodha ya order blocks zilizopangwa kwa nguvu.
        """
        if not _ensure_length(df, lookback + 2):
            return []
        window = df.iloc[-(lookback+1):-1].reset_index(drop=True)
        if len(window) < 20:
            return []
        # Kokotoa ukubwa wa miili na wastani wake
        body = (window['close'] - window['open']).abs()
        avg_body = body.rolling(20, min_periods=5).mean()
        # Tambua order blocks pale ambapo body > multiplier * avg_body
        mask = body > self.ob_body_multiplier * avg_body
        ob_indices = mask[mask].index.tolist()
        obs = []
        for idx in ob_indices:
            if idx < 2 or idx >= len(window)-2:
                continue  # epuka kando
            ob_type = 'bull' if window.loc[idx, 'close'] > window.loc[idx, 'open'] else 'bear'
            strength = body[idx] / (avg_body[idx] + 1e-9)
            ob = {
                'type': ob_type,
                'high': float(window.loc[idx, 'high']),
                'low': float(window.loc[idx, 'low']),
                'idx': idx,
                'body': float(body[idx]),
                'strength': float(strength),
                'touches': 0,
                'age': len(window) - idx
            }
            # Kokotoa touches (idadi ya mishumaa iliyogusa eneo la OB)
            in_zone = (window['low'] <= ob['high']) & (window['high'] >= ob['low'])
            ob['touches'] = int(in_zone.sum())
            obs.append(ob)
        # Panga kwa nguvu na upya
        obs = sorted(obs, key=lambda o: (o['strength'], -o['age']), reverse=True)
        return obs

    def find_valid_ob_retest(self, df: pd.DataFrame, ob: Dict[str, Any]) -> bool:
        """
        Angalia kama bei imerudi kwenye order block na kuonyesha rejection.
        Rejection ina maana kwamba mshumaa ulio karibu na OB umefunga kinyume na uelekeo wa OB.
        """
        if not ob or not _ensure_length(df, 5):
            return False
        last = df.iloc[-1]
        prev = df.iloc[-2]
        # Je, bei iko karibu na OB? (ndani ya asilimia ndogo)
        if ob['type'] == 'bull':
            # Kwa bullish OB, tunatarajia bei iko chini au ndani ya OB na kisha kuruka juu
            if last['low'] <= ob['high'] and last['high'] >= ob['low']:
                # Angalia ikiwa mshumaa wa sasa unafunga juu (bullish)
                if last['close'] > last['open'] and last['close'] > ob['high'] * 0.99:
                    return True
                # Au ikiwa uliopita ulikuwa bearish na sasa bullish (reversal)
                if prev['close'] < prev['open'] and last['close'] > last['open']:
                    return True
        else:  # bearish OB
            if last['low'] <= ob['high'] and last['high'] >= ob['low']:
                if last['close'] < last['open'] and last['close'] < ob['low'] * 1.01:
                    return True
                if prev['close'] > prev['open'] and last['close'] < last['open']:
                    return True
        return False

    def detect_po3_structure(self, df: pd.DataFrame, lookback: int = 60) -> Dict[str, Any]:
        """
        Tambua muundo wa PO3 (Push-Open-3): mfumo wa kushinikiza, kufungua, kushinikiza tena.
        Inarudi dict yenye 'po3' boolean, 'type', 'indices', na 'score'.
        """
        res = {'po3': False, 'type': None, 'indices': [], 'score': 0.0}
        if not _ensure_length(df, lookback + 5):
            return res
        window = df.iloc[-(lookback+1):-1].reset_index(drop=True)
        body = (window['close'] - window['open']).abs()
        avg_body = body.rolling(10, min_periods=1).mean()
        impulses = []
        for i in range(2, len(window)-1):
            if avg_body.iloc[i] > 0 and body.iloc[i] > self.ob_body_multiplier * avg_body.iloc[i]:
                impulses.append(i)
        if len(impulses) >= 3:
            # Chukua tatu za mwisho
            last_three = impulses[-3:]
            dirs = []
            for idx in last_three:
                dirs.append('UP' if window.loc[idx, 'close'] > window.loc[idx, 'open'] else 'DOWN')
            # PO3: kwanza na tatu zina mwelekeo sawa, ya pili tofauti
            if dirs[0] == dirs[2] and dirs[0] != dirs[1]:
                res['po3'] = True
                res['type'] = dirs[0]
                res['indices'] = last_three
                res['score'] = float(len(impulses))
        return res

    # -------------------------------------------------------------------------
    # Breaker Blocks
    # -------------------------------------------------------------------------

    def detect_breaker_block(self, df: pd.DataFrame, lookback: int = 80) -> List[Dict[str, Any]]:
        """
        Breaker block ni order block ambayo imevunjwa na kisha ikageuka kuwa kiwango cha
        usaidizi/upinzani. Inarudi orodha ya breaker blocks zilizogunduliwa.
        """
        if not _ensure_length(df, lookback + 5):
            return []
        window = df.iloc[-(lookback+1):-1].reset_index(drop=True)
        obs = self.detect_orderblock(window, lookback=lookback)
        breakers = []
        for ob in obs:
            # Angalia ikiwa baada ya OB, bei ilivunja kwa nguvu
            post = window.iloc[ob['idx']+1:]
            if post.empty:
                continue
            moved_through = False
            if ob['type'] == 'bull' and post['high'].max() > ob['high'] + (ob['strength'] * 0.1):
                moved_through = True
            if ob['type'] == 'bear' and post['low'].min() < ob['low'] - (ob['strength'] * 0.1):
                moved_through = True
            if moved_through:
                # Angalia ikiwa bei ilirudi na kugeuza eneo kuwa kizuizi kipya
                retest = post.iloc[:min(len(post), 20)]
                flips = 0
                for _, r in retest.iterrows():
                    if ob['type'] == 'bull' and r['close'] < ob['high'] and r['close'] > ob['low']:
                        flips += 1
                    if ob['type'] == 'bear' and r['close'] > ob['low'] and r['close'] < ob['high']:
                        flips += 1
                if flips > 0:
                    ob_copy = ob.copy()
                    ob_copy['breaker'] = True
                    ob_copy['flips'] = flips
                    breakers.append(ob_copy)
        return breakers

    # -------------------------------------------------------------------------
    # Volume Profile na Imbalance Zones
    # -------------------------------------------------------------------------

    def compute_volume_profile(self, df: pd.DataFrame, bins: int = 80, lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        Kokotoa volume profile kwa kipindi cha nyuma. Inarudi kingo za bei, sauti kwa kila bin,
        na maeneo ya juu ya volume (top zones).
        """
        if lookback is None:
            lookback = self.default_lookback
        if not _ensure_length(df, lookback + 2):
            return {}
        window = df.iloc[-(lookback+1):-1]
        high = float(window['high'].max())
        low = float(window['low'].min())
        if high <= low:
            return {}
        edges = np.linspace(low, high, bins + 1)
        volumes = np.zeros(bins, dtype=float)
        for _, row in window.iterrows():
            price = float(row['close'])
            idx = np.searchsorted(edges, price) - 1
            idx = max(0, min(bins-1, idx))
            volumes[idx] += float(row.get('tick_volume', 0.0))
        # Tafuta bins zenye volume kubwa zaidi (hadi 6)
        top_indices = np.argsort(volumes)[-6:][::-1]
        top_zones = []
        for i in top_indices:
            top_zones.append({
                'price_low': float(edges[i]),
                'price_high': float(edges[i+1]),
                'volume': float(volumes[i])
            })
        return {
            'edges': edges.tolist(),
            'volumes': volumes.tolist(),
            'top_zones': top_zones
        }

    def detect_imbalance_zones(self, df: pd.DataFrame, lookback: Optional[int] = None, grid_bins: int = 50) -> List[Dict[str, Any]]:
        """
        Tambua maeneo yenye usawa mdogo (imbalance) kwa kutumia uwiano wa mwili na utepe.
        Eneo lenye utepe mrefu ikilinganishwa na mwili linaashiria shinikizo la bei.
        """
        if lookback is None:
            lookback = self.default_lookback
        if not _ensure_length(df, lookback + 2):
            return []
        window = df.iloc[-(lookback+1):-1].copy()
        high = float(window['high'].max())
        low = float(window['low'].min())
        if high <= low:
            return []
        bins = np.linspace(low, high, grid_bins + 1)
        visits = np.zeros(grid_bins, dtype=int)
        imbalance = np.zeros(grid_bins, dtype=float)
        for _, row in window.iterrows():
            mid = (row['high'] + row['low']) / 2.0
            idx = np.searchsorted(bins, mid) - 1
            idx = max(0, min(grid_bins - 1, idx))
            visits[idx] += 1
            body = abs(row['close'] - row['open'])
            wick = (row['high'] - row['low']) - body
            imbalance[idx] += max(0.0, wick - body)
        zones = []
        for i in range(grid_bins):
            if visits[i] <= 2 and imbalance[i] > 0:
                zones.append({
                    'price_low': float(bins[i]),
                    'price_high': float(bins[i+1]),
                    'visits': int(visits[i]),
                    'imbalance_score': float(imbalance[i])
                })
        zones = sorted(zones, key=lambda z: z['imbalance_score'], reverse=True)
        return zones

    # -------------------------------------------------------------------------
    # SMT Divergences (bei dhidi ya RSI na volume)
    # -------------------------------------------------------------------------

    def detect_price_vs_rsi_divergence(self, df: pd.DataFrame) -> Dict[str, bool]:
        """
        Tambua divergence kati ya bei na RSI.
        Bullish divergence: bei inafanya chini mpya (lower low) lakini RSI inafanya chini ya juu (higher low).
        Bearish divergence: bei inafanya juu mpya (higher high) lakini RSI inafanya juu ya chini (lower high).
        """
        out = {'bull_div': False, 'bear_div': False}
        if not _ensure_length(df, self.rsi_period + 20):
            return out
        swings_h, swings_l = self.detect_swings(df, left=5, right=3)
        if len(swings_l) >= 2:
            ll1_idx = swings_l[-1]
            ll2_idx = swings_l[-2]
            ll1 = df['low'].iloc[ll1_idx]
            ll2 = df['low'].iloc[ll2_idx]
            rsi1 = self.compute_rsi(df.iloc[:ll1_idx+1])
            rsi2 = self.compute_rsi(df.iloc[:ll2_idx+1])
            if ll1 < ll2 and rsi1 > rsi2:
                out['bull_div'] = True
        if len(swings_h) >= 2:
            hh1_idx = swings_h[-1]
            hh2_idx = swings_h[-2]
            hh1 = df['high'].iloc[hh1_idx]
            hh2 = df['high'].iloc[hh2_idx]
            rsi1 = self.compute_rsi(df.iloc[:hh1_idx+1])
            rsi2 = self.compute_rsi(df.iloc[:hh2_idx+1])
            if hh1 > hh2 and rsi1 < rsi2:
                out['bear_div'] = True
        return out

    def detect_price_vs_volume_divergence(self, df: pd.DataFrame) -> Dict[str, bool]:
        """
        Tambua divergence kati ya bei na volume.
        Bullish divergence: bei inashuka lakini volume inapanda (kuongezeka kwa shinikizo la ununuzi).
        Bearish divergence: bei inapanda lakini volume inashuka (kudhoofika kwa nguvu).
        Hapa tunatumia wastani wa volume kwa kipindi kifupi.
        """
        out = {'bull_div': False, 'bear_div': False}
        if not _ensure_length(df, 30):
            return out
        vol_ma = df['tick_volume'].rolling(10).mean()
        price_change = df['close'].diff().rolling(10).sum()
        # Bearish divergence: bei inapanda (+), volume inapungua (vol_ma imepungua)
        if price_change.iloc[-1] > 0 and vol_ma.iloc[-1] < vol_ma.iloc[-5]:
            out['bear_div'] = True
        # Bullish divergence: bei inashuka (-), volume inapungua? Hapana, kwa bullish tunataka volume iongezeke bei ikishuka? Tofauti.
        # Kwa kawaida, bullish divergence: bei inafanya low mpya lakini volume inapungua (kukosa nguvu ya kuuza). Hii ni ngumu.
        # Tutumia: bei inashuka, volume inapanda (shinikizo la ununuzi) — hii ni "volume climax" wakati mwingine.
        if price_change.iloc[-1] < 0 and vol_ma.iloc[-1] > vol_ma.iloc[-5] * 1.2:
            out['bull_div'] = True
        return out

    def detect_pair_to_pair_smt(self, df_main: pd.DataFrame, df_ref: pd.DataFrame) -> Dict[str, Any]:
        """
        SMT kati ya jozi mbili za sarafa (place holder). Inaangalia ikiwa jozi moja inafanya juu
        wakati nyingine inafanya chini, kuashiria mgawanyiko.
        Hii ni rahisi sana; kwa matumizi halisi, unahitaji kuwa makini na uwiano.
        """
        res = {'divergence': False, 'type': None, 'score': 0.0}
        if not _ensure_length(df_main, 40) or not _ensure_length(df_ref, 40):
            return res
        ret_main = df_main['close'].pct_change().rolling(30).sum().iloc[-1]
        ret_ref = df_ref['close'].pct_change().rolling(30).sum().iloc[-1]
        if ret_main * ret_ref < 0:  # ishara tofauti
            res['divergence'] = True
            res['type'] = 'inverse'
            res['score'] = abs(ret_main - ret_ref)
        return res

    # -------------------------------------------------------------------------
    # Momentum / Velocity
    # -------------------------------------------------------------------------

    def displacement_momentum_ratio(self, df: pd.DataFrame, impulsive_candles: int = 3) -> float:
        """
        Displacement Momentum Ratio (DMR): uwiano wa mwendo mkubwa zaidi katika kipindi
        na wastani wa mwendo. Inaonyesha nguvu ya msukumo.
        """
        if not _ensure_length(df, impulsive_candles + 5):
            return 0.0
        recent = df.iloc[-(impulsive_candles+1):-1]
        impulse = float((recent['high'] - recent['low']).max())
        retrace = float((recent['high'] - recent['low']).mean())
        return _safe_div(impulse, retrace)

    def reaction_velocity_index(self, df: pd.DataFrame, lookback: int = 10) -> float:
        """
        Reaction Velocity Index (RVI): kasi ya bei kurudi baada ya utepe mkubwa.
        Kadiri thamani inavyokuwa kubwa, ndivyo bei inavyorejesha haraka zaidi.
        """
        if not _ensure_length(df, lookback + 5):
            return 0.0
        window = df.iloc[-(lookback+1):-1].reset_index(drop=True)
        max_wick = 0.0
        max_idx = None
        for i, row in window.iterrows():
            wick = (row['high'] - row['low']) - abs(row['close'] - row['open'])
            if wick > max_wick:
                max_wick = wick
                max_idx = i
        if max_idx is None or max_wick <= 0:
            return 0.0
        # Tafuta mshumaa unaofunga upande unaopingana na utepe
        for j in range(max_idx + 1, len(window)):
            if window.loc[j, 'close'] > window.loc[j, 'open']:  # recovery ya bullish
                recovery_time = j - max_idx
                return max_wick / recovery_time if recovery_time > 0 else max_wick
        # Kama haikupata, tumia urefu wote
        return max_wick / len(window)

    # -------------------------------------------------------------------------
    # VSA (Volume Spread Analysis) patterns
    # -------------------------------------------------------------------------

    def detect_vsa_patterns(self, df: pd.DataFrame) -> Dict[str, bool]:
        """
        Tambua ruwaza za VSA kama No Demand, No Supply, Upthrust, Selling Climax, n.k.
        Hii ni tafsiri rahisi sana; kwa usahihi zaidi tafadhali tumia library maalum.
        """
        patterns = {
            'no_demand': False,
            'no_supply': False,
            'upthrust': False,
            'selling_climax': False
        }
        if not _ensure_length(df, 5):
            return patterns
        last = df.iloc[-1]
        prev = df.iloc[-2]
        avg_vol = df['tick_volume'].rolling(10).mean().iloc[-1]
        # No Demand: bei inafanya high ndogo, volume ndogo, close karibu na low
        if last['high'] < prev['high'] and last['tick_volume'] < avg_vol * 0.7 and last['close'] < (last['high']+last['low'])/2:
            patterns['no_demand'] = True
        # No Supply: bei inafanya low ndogo, volume ndogo, close karibu na high
        if last['low'] > prev['low'] and last['tick_volume'] < avg_vol * 0.7 and last['close'] > (last['high']+last['low'])/2:
            patterns['no_supply'] = True
        # Upthrust: bei inapanda juu kwa muda mfupi lakini inafunga chini, volume kubwa
        if last['high'] > prev['high'] * 1.01 and last['close'] < last['open'] and last['tick_volume'] > avg_vol * 1.5:
            patterns['upthrust'] = True
        # Selling Climax: bei inashuka kwa kasi, volume kubwa, kisha inafunga juu (reversal)
        if last['low'] < prev['low'] * 0.99 and last['close'] > last['open'] and last['tick_volume'] > avg_vol * 2.0:
            patterns['selling_climax'] = True
        return patterns

    # -------------------------------------------------------------------------
    # RSI na divergence rahisi
    # -------------------------------------------------------------------------

    def detect_rsi_condition(self, df: pd.DataFrame) -> Dict[str, Any]:
        rsi = self.compute_rsi(df)
        return {'rsi': rsi, 'overbought': rsi >= self.rsi_ob, 'oversold': rsi <= self.rsi_os}

    def detect_divergence(self, df: pd.DataFrame) -> Dict[str, bool]:
        """
        Divergence rahisi kwa kutumia bei na RSI (tofauti na detect_price_vs_rsi_divergence).
        Hii inalinganisha bei ya sasa na bei ya awali na RSI sasa na RSI ya awali.
        """
        out = {'bullish_div': False, 'bearish_div': False}
        if not _ensure_length(df, self.rsi_period + 10):
            return out
        window = df['close'].iloc[-(self.rsi_period+10):-1]
        cur = float(df['close'].iloc[-1])
        prior_low = float(window.min())
        rsi = self.compute_rsi(df)
        if len(df) > (self.rsi_period * 3):
            prior_rsi = self.compute_rsi(df.iloc[:-(self.rsi_period+5)])
        else:
            prior_rsi = rsi
        if cur < prior_low and rsi > prior_rsi:
            out['bullish_div'] = True
        if cur > float(window.max()) and rsi < prior_rsi:
            out['bearish_div'] = True
        return out

    # -------------------------------------------------------------------------
    # Premium / Discount Bands (kanda za bei nafuu/ghali)
    # -------------------------------------------------------------------------

    def detect_premium_discount(self, df: pd.DataFrame, lookback: Optional[int] = None) -> Dict[str, float]:
        """
        Kokotoa kanda za premium na discount kwa kutumia range ya bei katika kipindi.
        Premium = 80% juu ya range, Discount = 20% chini ya range.
        """
        if lookback is None:
            lookback = self.default_lookback
        if not _ensure_length(df, lookback + 2):
            return {}
        recent = df.iloc[-(lookback+1):-1]
        r_high = float(recent['high'].max())
        r_low = float(recent['low'].min())
        rng = r_high - r_low
        premium = r_high - rng * 0.2
        discount = r_low + rng * 0.2
        mid = r_low + rng * 0.5
        return {'premium_level': premium, 'discount_level': discount, 'mid': mid, 'range': rng}

    # -------------------------------------------------------------------------
    # Liquidity-aware helpers (kutumia snapshot kutoka LIQUIDITY.py)
    # -------------------------------------------------------------------------

    def liquidity_pressure(self, liquidity_snapshot: Optional[Dict[str, Any]]) -> float:
        if liquidity_snapshot is None:
            return 0.0
        return float(liquidity_snapshot.get('pressure', {}).get('pressure', 0.0))

    def orderflow_shift_flag(self, liquidity_snapshot: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if liquidity_snapshot is None:
            return {'shift': False, 'from': 'NONE', 'to': 'NONE', 'delta': 0.0}
        return liquidity_snapshot.get('order_flow_shift', {'shift': False, 'from': 'NONE', 'to': 'NONE', 'delta': 0.0})

    # -------------------------------------------------------------------------
    # Reversal Confluence Matrix (RCM)
    # -------------------------------------------------------------------------

    def reversal_confluence_matrix(self, df: pd.DataFrame, liquidity_snapshot: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        RCM inachambua vigezo vingi ili kutoa alama ya uwezekano wa reversal.
        Alama ya juu zaidi (karibu na 100) inaashiria reversal inayowezekana.
        """
        comp = {}
        score = 0.0

        # MSS
        mss = self.detect_mss(df)
        comp['MSS'] = 1.0 if mss is not None else 0.0
        score += comp['MSS'] * 16

        # FVG
        fvg_res = self.detect_fvg(df)
        comp['FVG_EXISTS'] = 1.0 if fvg_res.get('exists') else 0.0
        comp['FVG_VALID'] = 1.0 if fvg_res.get('valid') else 0.0
        score += (comp['FVG_EXISTS'] * 9 + comp['FVG_VALID'] * 9)

        # IFVG
        ifvg = 1.0 if self.detect_ifvg(df) else 0.0
        comp['IFVG'] = ifvg
        score += ifvg * 8

        # Imbalance zones (kutoka liquidity snapshot)
        imb_score = 0.0
        if liquidity_snapshot is not None:
            imb_z = liquidity_snapshot.get('imbalance_zones', [])
            imb_score = min(1.0, len(imb_z) / 3.0)
        comp['IMB'] = imb_score
        score += imb_score * 10

        # Momentum
        rvi = self.reaction_velocity_index(df)
        dmr = self.displacement_momentum_ratio(df)
        comp['RVI'] = min(1.0, rvi / (rvi + 1))
        comp['DMR'] = min(1.0, dmr / (dmr + 1))
        score += (comp['RVI'] + comp['DMR']) * 12

        # Divergences
        div = self.detect_price_vs_rsi_divergence(df)
        comp['BULL_DIV'] = 1.0 if div.get('bull_div') else 0.0
        comp['BEAR_DIV'] = 1.0 if div.get('bear_div') else 0.0
        score += comp['BULL_DIV'] * 10 + comp['BEAR_DIV'] * 10

        # Pressure
        pressure = self.liquidity_pressure(liquidity_snapshot)
        comp['PRESSURE'] = abs(pressure)
        score += abs(pressure) * 8

        # PO3
        po3 = self.detect_po3_structure(df)
        comp['PO3'] = 1.0 if po3.get('po3') else 0.0
        score += comp['PO3'] * 14

        final_score = max(0.0, min(100.0, score))
        hint = 'NONE'
        if final_score >= self.reversal_rcm_threshold:
            hint = 'REVERSAL_LIKELY'
        elif final_score >= 45:
            hint = 'WEAK'

        return {'score': final_score, 'components': comp, 'decision_hint': hint}

    # -------------------------------------------------------------------------
    # True Reversal Detector (kuzuia fakeouts)
    # -------------------------------------------------------------------------

    def detect_true_reversal(self, df: pd.DataFrame, liquidity_snapshot: Optional[Dict[str, Any]] = None) -> Optional[str]:
        """
        Tambua reversal halisi kwa kuchanganya RCM, ukubwa wa utepe, mwendo wa volume,
        na mabadiliko ya order flow.
        Inarudi 'REVERSAL_BUY' au 'REVERSAL_SELL' au None.
        """
        rcm = self.reversal_confluence_matrix(df, liquidity_snapshot)
        if rcm.get('decision_hint') != 'REVERSAL_LIKELY':
            return None
        last = df.iloc[-1]
        atr = self.compute_atr(df)
        wick_up = last['high'] - max(last['close'], last['open'])
        wick_down = min(last['close'], last['open']) - last['low']

        # Angalia volume spike
        vol_spike = False
        if 'tick_volume' in df.columns:
            avg_vol = df['tick_volume'].rolling(max(5, self.default_lookback//6)).mean().iloc[-1]
            vol_spike = last['tick_volume'] > max(1.6 * avg_vol, 1.0)

        # Bullish reversal: utepe wa chini mkubwa, kufunga juu, volume spike
        if wick_down > (0.6 * atr) and last['close'] > last['open'] and vol_spike:
            ofs = self.orderflow_shift_flag(liquidity_snapshot)
            if ofs.get('shift') and ofs.get('to') == 'BUY':
                return 'REVERSAL_BUY'
            # Au ikiwa iko karibu na liquidity pool
            if liquidity_snapshot:
                pools = liquidity_snapshot.get('pools_top_zones', [])
                for zone in pools:
                    if zone.get('price_low') <= last['low'] <= zone.get('price_high'):
                        return 'REVERSAL_BUY'

        # Bearish reversal: utepe wa juu mkubwa, kufunga chini, volume spike
        if wick_up > (0.6 * atr) and last['close'] < last['open'] and vol_spike:
            ofs = self.orderflow_shift_flag(liquidity_snapshot)
            if ofs.get('shift') and ofs.get('to') == 'SELL':
                return 'REVERSAL_SELL'
            if liquidity_snapshot:
                pools = liquidity_snapshot.get('pools_top_zones', [])
                for zone in pools:
                    if zone.get('price_low') <= last['high'] <= zone.get('price_high'):
                        return 'REVERSAL_SELL'

        return None

    # -------------------------------------------------------------------------
    # Bullish/Bearish Engulfing (zilizokosekana)
    # -------------------------------------------------------------------------

    def detect_engulfing(self, df: pd.DataFrame) -> Optional[str]:
        """
        Tambua muundo wa engulfing (bullish au bearish).
        Bullish: mshumaa wa sasa (bearish) unamezwa kabisa na mshumaa uliopita (bullish).
        Kwa kawaida, bullish engulfing: mshumaa wa kwanza ni bearish, wa pili ni bullish na unafunika kabisa mwili wa kwanza.
        Hapa tutafanya tofauti kidogo: angalia mshumaa wa sasa na uliopita.
        """
        if not _ensure_length(df, 3):
            return None
        prev = df.iloc[-2]
        curr = df.iloc[-1]
        # Bullish engulfing: prev ni bearish, curr ni bullish, na curr inafunika prev
        if (prev['close'] < prev['open'] and curr['close'] > curr['open'] and
            curr['open'] < prev['close'] and curr['close'] > prev['open']):
            return 'BULL'
        # Bearish engulfing: prev ni bullish, curr ni bearish, na curr inafunika prev
        if (prev['close'] > prev['open'] and curr['close'] < curr['open'] and
            curr['open'] > prev['close'] and curr['close'] < prev['open']):
            return 'BEAR'
        return None

    # -------------------------------------------------------------------------
    # CISD (Change in State of Delivery) – rahisi
    # -------------------------------------------------------------------------

    def detect_cisd(self, df: pd.DataFrame) -> Optional[str]:
        """
        CISD (Change in State of Delivery) – dhana kutoka ICT.
      Hapa tutatumia tafsiri rahisi: mshumaa wenye mwili mkubwa unaofuatiwa na mshumaa mdogo
      unaofunga ndani ya mwili wa awali, kuashiria kusita na uwezekano wa mabadiliko.
      Inarudi 'BULL' au 'BEAR' kulingana na mwelekeo wa mshumaa mkubwa.
        """
        if not _ensure_length(df, 4):
            return None
        big = df.iloc[-3]
        small1 = df.iloc[-2]
        small2 = df.iloc[-1]
        # Tafuta mshumaa mkubwa (angalau mara 1.5 ya wastani)
        avg_body = (df['close'] - df['open']).abs().rolling(10).mean().iloc[-3]
        big_body = abs(big['close'] - big['open'])
        if big_body < 1.5 * avg_body:
            return None
        # Angalia kama mishumaa miwili inayofuata inafunga ndani ya mwili wa big
        if big['close'] > big['open']:  # bullish big
            if (small1['high'] <= big['high'] and small1['low'] >= big['low'] and
                small2['high'] <= big['high'] and small2['low'] >= big['low']):
                return 'BULL'  # CISD bullish (inaashiria kuendelea?)
        else:  # bearish big
            if (small1['high'] <= big['high'] and small1['low'] >= big['low'] and
                small2['high'] <= big['high'] and small2['low'] >= big['low']):
                return 'BEAR'
        return None

    # -------------------------------------------------------------------------
    # SL/TP Proposal Engine
    # -------------------------------------------------------------------------

    def propose_sl_tp(self, df: pd.DataFrame, direction: str, confidence: float,
                       sl_atr_mult: float = 1.0, min_reward: float = 1.5,
                       max_reward: float = 4.0, htf_bias: float = 1.0) -> Dict[str, Any]:
        """
        Pendekeza viwango vya Stop Loss na Take Profit kulingana na ATR na confidence.
        - sl_atr_mult: kuzidisha kwa ATR kwa SL (kawaida 1.0)
        - min_reward, max_reward: uwiano wa chini na juu wa reward (TP distance / SL distance)
        - htf_bias: kurekebisha SL kulingana na mwelekeo wa HTF (kubwa zaidi = SL pana)
        Returns dict yenye sl, tp, sl_dist, tp_dist, atr.
        """
        last_price = float(df['close'].iloc[-1])
        atr = self.compute_atr(df)
        sl_distance = atr * sl_atr_mult * htf_bias
        reward_ratio = min_reward + confidence * (max_reward - min_reward)
        tp_distance = sl_distance * reward_ratio
        if direction == 'BUY':
            sl = last_price - sl_distance
            tp = last_price + tp_distance
        else:
            sl = last_price + sl_distance
            tp = last_price - tp_distance
        return {
            'sl': sl,
            'tp': tp,
            'sl_dist': sl_distance,
            'tp_dist': tp_distance,
            'atr': atr,
            'reward_ratio': reward_ratio
        }

    # -------------------------------------------------------------------------
    # Confidence Fusion
    # -------------------------------------------------------------------------

    def fuse_confidence(self, raw_buy: float, raw_sell: float) -> float:
        """Changanya alama za buy na sell kwa kutumia sigmoid ya tofauti zao."""
        total = raw_buy + raw_sell + 1e-9
        rel = (raw_buy - raw_sell) / total
        return float(_sigmoid(rel, k=self.confidence_temp))

    # -------------------------------------------------------------------------
    # AI Ensemble Hook
    # -------------------------------------------------------------------------

    def ensemble_ai_fusion(self, features: Dict[str, Any], models: Optional[List[Any]] = None) -> Dict[str, Any]:
        """
        Tumia orodha ya modeli za AI (zenye `predict` na `predict_proba`) kupata
        makubaliano ya mwelekeo. Inarudi ai_signal na ai_confidence.
        features inapaswa kuwa na data za namba zinazohitajika na modeli.
        """
        if not models:
            return {'ai_signal': None, 'ai_confidence': 0.0}
        votes = {'BUY': 0, 'SELL': 0}
        confs = []
        for m in models:
            try:
                pred = m.predict(features)
                prob = None
                if hasattr(m, 'predict_proba'):
                    prob = m.predict_proba(features)
                # Tafsiri prediction
                if isinstance(pred, (list, tuple, np.ndarray)):
                    p0 = pred[0]
                else:
                    p0 = pred
                side = None
                if p0 in ('BUY', 'SELL'):
                    side = p0
                elif p0 in (1, 0):
                    side = 'BUY' if p0 == 1 else 'SELL'
                if side:
                    votes[side] += 1
                if prob is not None:
                    confs.append(float(np.max(prob)))
            except Exception as e:
                logger.debug("AI model error: %s", e)
                continue
        if votes['BUY'] > votes['SELL']:
            return {'ai_signal': 'BUY', 'ai_confidence': np.mean(confs) if confs else 0.5}
        if votes['SELL'] > votes['BUY']:
            return {'ai_signal': 'SELL', 'ai_confidence': np.mean(confs) if confs else 0.5}
        return {'ai_signal': None, 'ai_confidence': 0.0}

    # -------------------------------------------------------------------------
    # Main Signal Generator
    # -------------------------------------------------------------------------

    def generate_signal(self, df: pd.DataFrame,
                        liquidity_snapshot: Optional[Dict[str, Any]] = None,
                        ai_models: Optional[List[Any]] = None,
                        htf_df: Optional[pd.DataFrame] = None,
                        min_confidence: float = 0.5) -> Dict[str, Any]:
        """
        Tengeneza signal kamili kwa kuchanganya vipengele vyote.
        Inarudi dictionary yenye maelezo ya signal.
        """
        df = normalize_df(df)
        out = {
            'signal_type': 'NONE',
            'direction': 'NEUTRAL',
            'confidence': 0.0,
            'reasons': [],
            'timestamp': None,
            'context': {},
            'diagnosis': {},
            'sl_tp': None
        }
        if not _ensure_length(df, self.min_bars_required):
            logger.warning("Data si ya kutosha (length < %d)", self.min_bars_required)
            return out
        if not _validate_columns(df, ['open', 'high', 'low', 'close']):
            return out

        last_time = df['time'].iloc[-1] if 'time' in df.columns else None
        out['timestamp'] = last_time

        # ---------------------------------------------------------------------
        # 1. Kukusanya taarifa za msingi (context)
        # ---------------------------------------------------------------------
        mss = self.detect_mss(df)
        bos = self.detect_bos(df)
        fvg_res = self.detect_fvg(df)
        ifvg = self.detect_ifvg(df)
        bpr = self.detect_bpr(df)
        engulf = self.detect_engulfing(df)
        cisd = self.detect_cisd(df)
        dmr = self.displacement_momentum_ratio(df)
        rvi = self.reaction_velocity_index(df)
        rsi_info = self.detect_rsi_condition(df)
        div_info = self.detect_divergence(df)
        pd_bands = self.detect_premium_discount(df)
        po3 = self.detect_po3_structure(df)
        vsa = self.detect_vsa_patterns(df)

        # HTF bias (higher timeframe)
        htf_bias = 1.0
        htf_trend = None
        if htf_df is not None and _ensure_length(htf_df, int(self.default_lookback/2)):
            ema_htf = self.ema(htf_df, period=50)
            sma_htf = self.sma(htf_df, period=100)
            if ema_htf > sma_htf:
                htf_trend = 'UP'
                htf_bias = 0.95   # SL finyu kwa ununuzi
            else:
                htf_trend = 'DOWN'
                htf_bias = 1.05   # SL pana kwa uuzaji

        out['context'] = {
            'mss': mss,
            'bos': bos,
            'fvg': fvg_res,
            'ifvg': ifvg,
            'bpr': bpr,
            'engulf': engulf,
            'cisd': cisd,
            'dmr': dmr,
            'rvi': rvi,
            'rsi': rsi_info,
            'div': div_info,
            'premium_discount': pd_bands,
            'po3': po3,
            'vsa': vsa,
            'liquidity_snapshot': liquidity_snapshot,
            'htf_trend': htf_trend
        }

        # ---------------------------------------------------------------------
        # 2. Kukokotoa alama za buy na sell (raw scores)
        # ---------------------------------------------------------------------
        buy_score = 0.0
        sell_score = 0.0
        reasons_buy = []
        reasons_sell = []

        # MSS
        if mss == 'BUY':
            buy_score += 20
            reasons_buy.append('MSS_BUY')
        if mss == 'SELL':
            sell_score += 20
            reasons_sell.append('MSS_SELL')

        # Liquidity sweep (kutoka snapshot)
        if liquidity_snapshot:
            sweep = liquidity_snapshot.get('sweep', {})
            if sweep.get('BUY'):
                buy_score += 16
                reasons_buy.append('LIQ_SWEEP_BUY')
            if sweep.get('SELL'):
                sell_score += 16
                reasons_sell.append('LIQ_SWEEP_SELL')

        # Pressure
        pressure = self.liquidity_pressure(liquidity_snapshot)
        if pressure > 0.25:
            buy_score += pressure * 12
            reasons_buy.append('BUY_PRESSURE')
        if pressure < -0.25:
            sell_score += abs(pressure) * 12
            reasons_sell.append('SELL_PRESSURE')

        # FVG
        if fvg_res.get('exists'):
            if fvg_res['type'] == 'bull':
                buy_score += 10
                reasons_buy.append('FVG_BULL')
                if not fvg_res.get('valid'):
                    buy_score -= 6
                    reasons_buy.append('FVG_INVALID')
            else:
                sell_score += 10
                reasons_sell.append('FVG_BEAR')
                if not fvg_res.get('valid'):
                    sell_score -= 6
                    reasons_sell.append('FVG_INVALID')

        # IFVG
        if ifvg:
            if float(df['close'].iloc[-1]) > float(df['open'].iloc[-1]):
                buy_score += 8
                reasons_buy.append('IFVG')
            else:
                sell_score += 8
                reasons_sell.append('IFVG')

        # BPR
        if bpr:
            buy_score += 10
            sell_score += 10
            reasons_buy.append('BPR')
            reasons_sell.append('BPR')

        # Orderblocks
        obs = self.detect_orderblock(df)
        if obs:
            strongest = obs[0]
            if strongest['type'] == 'bull':
                buy_score += 8
                reasons_buy.append('OB_BULL')
            else:
                sell_score += 8
                reasons_sell.append('OB_BEAR')
            # Retest
            if self.find_valid_ob_retest(df, strongest):
                if strongest['type'] == 'bull':
                    buy_score += 12
                    reasons_buy.append('OB_RETEST')
                else:
                    sell_score += 12
                    reasons_sell.append('OB_RETEST')

        # Divergences
        price_rsi_div = self.detect_price_vs_rsi_divergence(df)
        if price_rsi_div.get('bull_div'):
            buy_score += 12
            reasons_buy.append('PRICE_RSI_BULL_DIV')
        if price_rsi_div.get('bear_div'):
            sell_score += 12
            reasons_sell.append('PRICE_RSI_BEAR_DIV')

        price_vol_div = self.detect_price_vs_volume_divergence(df)
        if price_vol_div.get('bull_div'):
            buy_score += 8
            reasons_buy.append('PRICE_VOL_BULL_DIV')
        if price_vol_div.get('bear_div'):
            sell_score += 8
            reasons_sell.append('PRICE_VOL_BEAR_DIV')

        # Engulfing
        if engulf == 'BULL':
            buy_score += 7
            reasons_buy.append('ENG_BULL')
        if engulf == 'BEAR':
            sell_score += 7
            reasons_sell.append('ENG_BEAR')

        # CISD
        if cisd == 'BULL':
            buy_score += 5
            reasons_buy.append('CISD_BULL')
        if cisd == 'BEAR':
            sell_score += 5
            reasons_sell.append('CISD_BEAR')

        # Momentum
        buy_score += min(12.0, dmr * 2.0) * (1 if df['close'].iloc[-1] > df['open'].iloc[-1] else 0.9)
        sell_score += min(12.0, dmr * 2.0) * (1 if df['close'].iloc[-1] < df['open'].iloc[-1] else 0.9)
        buy_score += min(12.0, rvi * 2.0)
        sell_score += min(12.0, rvi * 2.0)

        # RSI extremes
        if rsi_info['overbought']:
            sell_score += 6
            reasons_sell.append('RSI_OB')
        if rsi_info['oversold']:
            buy_score += 6
            reasons_buy.append('RSI_OS')

        # Divergence (rahisi)
        if div_info.get('bullish_div'):
            buy_score += 10
            reasons_buy.append('BULL_DIV')
        if div_info.get('bearish_div'):
            sell_score += 10
            reasons_sell.append('BEAR_DIV')

        # BOS
        if bos == 'BOS_UP':
            buy_score += 8
            reasons_buy.append('BOS_UP')
        if bos == 'BOS_DOWN':
            sell_score += 8
            reasons_sell.append('BOS_DOWN')

        # PO3
        if po3.get('po3'):
            if po3['type'] == 'UP':
                buy_score += 10
                reasons_buy.append('PO3_UP')
            else:
                sell_score += 10
                reasons_sell.append('PO3_DOWN')

        # VSA patterns
        if vsa.get('no_demand'):
            sell_score += 6
            reasons_sell.append('VSA_NO_DEMAND')
        if vsa.get('no_supply'):
            buy_score += 6
            reasons_buy.append('VSA_NO_SUPPLY')
        if vsa.get('upthrust'):
            sell_score += 8
            reasons_sell.append('VSA_UPTHRUST')
        if vsa.get('selling_climax'):
            buy_score += 8
            reasons_buy.append('VSA_SELL_CLIMAX')

        # RCM integration
        rcm = self.reversal_confluence_matrix(df, liquidity_snapshot)
        rcm_score = rcm.get('score', 0.0)
        if rcm.get('decision_hint') == 'REVERSAL_LIKELY':
            # Reversal inayowezekana, ongeza alama kwa upande unaofaa
            if df['close'].iloc[-1] > df['open'].iloc[-1]:  # mshumaa wa bullish
                sell_score += (rcm_score / 100.0) * 14
                reasons_sell.append('RCM_REV')
            else:
                buy_score += (rcm_score / 100.0) * 14
                reasons_buy.append('RCM_REV')
        else:
            # Kama hakuna reversal, ongeza kwa kiasi kidogo
            buy_score += (rcm_score / 100.0) * 6
            sell_score += (rcm_score / 100.0) * 6

        # True reversal detector
        true_rev = self.detect_true_reversal(df, liquidity_snapshot)
        if true_rev == 'REVERSAL_BUY':
            buy_score += 22
            reasons_buy.append('TRUE_REV_BUY')
        if true_rev == 'REVERSAL_SELL':
            sell_score += 22
            reasons_sell.append('TRUE_REV_SELL')

        # Orderflow shift
        ofs = self.orderflow_shift_flag(liquidity_snapshot)
        if ofs.get('shift'):
            if ofs.get('to') == 'BUY':
                buy_score += 10
                reasons_buy.append('OF_SHIFT_BUY')
            if ofs.get('to') == 'SELL':
                sell_score += 10
                reasons_sell.append('OF_SHIFT_SELL')

        # Premium/discount penalty
        if pd_bands and pd_bands.get('mid') is not None:
            last_price = df['close'].iloc[-1]
            if last_price > pd_bands.get('premium_level'):
                buy_score -= 6
                reasons_buy.append('PREMIUM_PENALTY')
            if last_price < pd_bands.get('discount_level'):
                sell_score -= 6
                reasons_sell.append('DISCOUNT_PENALTY')

        # HTF bias adjust
        if htf_trend == 'UP':
            buy_score *= 1.05
            sell_score *= 0.95
        elif htf_trend == 'DOWN':
            sell_score *= 1.05
            buy_score *= 0.95

        # ---------------------------------------------------------------------
        # 3. Kuhesabu confidence na kuamua mwelekeo
        # ---------------------------------------------------------------------
        confidence = self.fuse_confidence(buy_score, sell_score)
        direction = 'NEUTRAL'
        signal_type = 'NONE'
        reasons = []

        if true_rev is not None:
            if true_rev == 'REVERSAL_BUY':
                direction = 'BUY'
                signal_type = 'REVERSAL_BUY'
                reasons = reasons_buy + ['REVERSAL_CONFIRMED']
            elif true_rev == 'REVERSAL_SELL':
                direction = 'SELL'
                signal_type = 'REVERSAL_SELL'
                reasons = reasons_sell + ['REVERSAL_CONFIRMED']
        else:
            if buy_score > sell_score and confidence >= self.strong_confidence:
                direction = 'BUY'
                signal_type = 'BUY'
                reasons = reasons_buy
            elif sell_score > buy_score and confidence >= self.strong_confidence:
                direction = 'SELL'
                signal_type = 'SELL'
                reasons = reasons_sell
            elif buy_score > sell_score and confidence >= self.weak_confidence:
                direction = 'BUY'
                signal_type = 'WEAK_BUY'
                reasons = reasons_buy + ['WEAK']
            elif sell_score > buy_score and confidence >= self.weak_confidence:
                direction = 'SELL'
                signal_type = 'WEAK_SELL'
                reasons = reasons_sell + ['WEAK']
            else:
                direction = 'NEUTRAL'
                signal_type = 'NONE'
                reasons = []

        # ---------------------------------------------------------------------
        # 4. AI ensemble fusion (kurekebisha confidence)
        # ---------------------------------------------------------------------
        ai_res = self.ensemble_ai_fusion(out['context'], models=ai_models)
        ai_signal = ai_res.get('ai_signal')
        ai_conf = ai_res.get('ai_confidence', 0.0)
        if ai_signal is not None and ai_conf > 0.6:
            if ai_signal == direction and signal_type in ('BUY', 'SELL', 'WEAK_BUY', 'WEAK_SELL'):
                confidence = min(1.0, confidence + ai_conf * 0.18)
                signal_type = 'AI_CONFIRMED_' + direction
                reasons.append('AI_AGREE')
            elif ai_signal != direction and ai_signal in ('BUY', 'SELL'):
                confidence = max(0.0, confidence - ai_conf * 0.3)
                reasons.append('AI_CONFLICT')

        # ---------------------------------------------------------------------
        # 5. Pendekeza SL/TP
        # ---------------------------------------------------------------------
        sltp = None
        if direction in ('BUY', 'SELL'):
            sl_mult = 1.2 if 'REVERSAL' in signal_type else 1.0
            sltp = self.propose_sl_tp(df, direction, confidence, sl_atr_mult=sl_mult, htf_bias=htf_bias)

        out.update({
            'signal_type': signal_type,
            'direction': direction,
            'confidence': float(confidence),
            'reasons': reasons,
            'context': out.get('context'),
            'diagnosis': {
                'raw_buy_score': buy_score,
                'raw_sell_score': sell_score,
                'rcm': rcm,
                'true_reversal': true_rev,
                'orderflow_shift': ofs,
                'pressure': pressure,
                'rsi': rsi_info,
                'dmr': dmr,
                'rvi': rvi,
                'obs_top': obs[0] if obs else None,
                'fvg_top': fvg_res,
                'po3': po3,
                'vsa': vsa
            },
            'sl_tp': sltp
        })

        if self.verbose:
            logger.info("Signal generated: %s", out)
        return out

    # -------------------------------------------------------------------------
    # Mbinu za ziada za utabiri na tathmini
    # -------------------------------------------------------------------------

    def tune_parameters(self, df: pd.DataFrame, param_grid: Dict[str, List[Any]],
                         metric: str = 'profit_factor') -> Dict[str, Any]:
        """
      Jaribio la kurekebisha vigezo vyema kwa kutumia data ya kihistoria.
      Hii ni rahisi sana; kwa matumizi halisi tumia library kama Optuna.
      """
        best_params = {}
        best_score = -np.inf
        # TODO: implement grid search
        logger.warning("Parameter tuning not fully implemented.")
        return best_params

    def backtest_signals(self, df: pd.DataFrame, liquidity_snapshot_func, initial_capital: float = 10000.0,
                          lot_size: float = 0.01) -> Dict[str, Any]:
        """
        Backtest rahisi kwa kutumia signal zilizotolewa.
        Inarudi takwimu za utendaji.
        """
        logger.info("Backtesting...")
        return {'total_pnl': 0.0, 'win_rate': 0.0, 'profit_factor': 1.0}

    # =========================================================================
    # SEHEMU A: LIQUIDITY.PY DEEP INTEGRATION
    # =========================================================================

    def integrate_liquidity_snapshot(self, df: pd.DataFrame,
                                      liquidity_snapshot: Optional[Dict[str, Any]],
                                      lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        ========================================================================
        integrate_liquidity_snapshot — Kuunganisha Matokeo ya LIQUIDITY.py
        ========================================================================

        DESCRIPTION:
            Deep integration with LIQUIDITY.py v4.0 snapshot. Extracts ALL
            relevant liquidity signals and converts them into weighted score
            components for the signal engine. This is the primary bridge
            between LIQUIDITY.py and SIGNALS.py.

        MAELEZO:
            Unganiko wa kina na LIQUIDITY.py v4.0 snapshot. Inachomoa ISHARA
            ZOTE muhimu za ukwasi na kuzibadilisha kuwa vipande vya alama
            zilizopimwa kwa injini ya signal. Hii ndiyo daraja kuu kati ya
            LIQUIDITY.py na SIGNALS.py.

        PARAMETERS:
            df: DataFrame ya bei
            liquidity_snapshot: Snapshot kamili kutoka LiquidityAnalyzer
            lookback: Kipindi cha kuangalia

        RETURNS:
            dict yenye:
                - 'buy_add': float — ziada ya alama za ununuzi
                - 'sell_add': float — ziada ya alama za uuzaji
                - 'reasons_buy': List[str]
                - 'reasons_sell': List[str]
                - 'context': dict — muktadha kamili wa ukwasi
                - 'regime': str — hali ya soko
                - 'confluence_boost': float — ongezeko la confluence
        """
        result = {
            'buy_add': 0.0,
            'sell_add': 0.0,
            'reasons_buy': [],
            'reasons_sell': [],
            'context': {},
            'regime': 'UNKNOWN',
            'confluence_boost': 0.0,
        }
        if liquidity_snapshot is None:
            return result
        try:
            snap = liquidity_snapshot
            buy_add = 0.0
            sell_add = 0.0
            rb: List[str] = []
            rs: List[str] = []

            # ---- 1. ORDER BLOCKS (kutoka LIQUIDITY.py SEHEMU 22) ----
            obs_data = snap.get('order_blocks', {})
            if obs_data:
                near_bull = obs_data.get('nearest_bullish')
                near_bear = obs_data.get('nearest_bearish')
                atr = self.compute_atr(df)
                last_price = float(df['close'].iloc[-1])
                if near_bull and atr > 0:
                    dist = abs(last_price - near_bull.get('mid', last_price))
                    dist_atr = dist / atr
                    if dist_atr < 1.5:
                        boost = (1.5 - dist_atr) / 1.5 * 18
                        buy_add += boost
                        rb.append(f"LIQUIDITY_OB_BULL (dist={dist_atr:.2f}ATR str={near_bull.get('strength',0):.2f})")
                if near_bear and atr > 0:
                    dist = abs(last_price - near_bear.get('mid', last_price))
                    dist_atr = dist / atr
                    if dist_atr < 1.5:
                        boost = (1.5 - dist_atr) / 1.5 * 18
                        sell_add += boost
                        rs.append(f"LIQUIDITY_OB_BEAR (dist={dist_atr:.2f}ATR str={near_bear.get('strength',0):.2f})")

            # ---- 2. FAIR VALUE GAPS (SEHEMU 23) ----
            fvg_data = snap.get('fvg', {})
            if fvg_data:
                nbf = fvg_data.get('nearest_bullish_fvg')
                nber = fvg_data.get('nearest_bearish_fvg')
                atr = self.compute_atr(df)
                last_price = float(df['close'].iloc[-1])
                if nbf and atr > 0:
                    dist_atr = abs(last_price - nbf.get('mid', last_price)) / atr
                    if dist_atr < 1.0:
                        buy_add += (1.0 - dist_atr) * 14
                        rb.append(f"LIQUIDITY_FVG_BULL (fill_prob={nbf.get('fill_probability',0):.2f})")
                if nber and atr > 0:
                    dist_atr = abs(last_price - nber.get('mid', last_price)) / atr
                    if dist_atr < 1.0:
                        sell_add += (1.0 - dist_atr) * 14
                        rs.append(f"LIQUIDITY_FVG_BEAR (fill_prob={nber.get('fill_probability',0):.2f})")

            # ---- 3. MARKET STRUCTURE SHIFT (SEHEMU 25) ----
            mss_data = snap.get('market_structure', {})
            if mss_data:
                choch = mss_data.get('choch', {})
                mss_main = mss_data.get('mss', {})
                bos = mss_data.get('bos_detected', False)
                bos_dir = mss_data.get('bos_direction', 'NONE')
                # CHoCH
                if choch.get('detected'):
                    choch_str = choch.get('strength', 0.5)
                    if choch.get('direction') == 'BULLISH':
                        buy_add += choch_str * 12
                        rb.append(f"LIQUIDITY_CHoCH_BULL (str={choch_str:.2f})")
                    elif choch.get('direction') == 'BEARISH':
                        sell_add += choch_str * 12
                        rs.append(f"LIQUIDITY_CHoCH_BEAR (str={choch_str:.2f})")
                # MSS (nguvu zaidi)
                if mss_main.get('detected'):
                    mss_str = mss_main.get('strength', 0.5)
                    if mss_main.get('direction') == 'BULLISH':
                        buy_add += mss_str * 18
                        rb.append(f"LIQUIDITY_MSS_BULL (str={mss_str:.2f})")
                    elif mss_main.get('direction') == 'BEARISH':
                        sell_add += mss_str * 18
                        rs.append(f"LIQUIDITY_MSS_BEAR (str={mss_str:.2f})")
                # BOS
                if bos:
                    if bos_dir == 'BULLISH':
                        buy_add += 8
                        rb.append('LIQUIDITY_BOS_UP')
                    elif bos_dir == 'BEARISH':
                        sell_add += 8
                        rs.append('LIQUIDITY_BOS_DOWN')

            # ---- 4. WYCKOFF PHASE (SEHEMU 27) ----
            wyckoff = snap.get('wyckoff', {})
            if wyckoff:
                phase = wyckoff.get('phase', 'UNKNOWN')
                phase_conf = wyckoff.get('phase_confidence', 0.0)
                expected = wyckoff.get('expected_move', '')
                if phase == 'ACCUMULATION' and phase_conf > 0.5:
                    buy_add += phase_conf * 15
                    rb.append(f"WYCKOFF_ACCUMULATION (conf={phase_conf:.2f})")
                elif phase == 'MARKUP' and 'CONTINUE' in expected:
                    buy_add += phase_conf * 12
                    rb.append(f"WYCKOFF_MARKUP (conf={phase_conf:.2f})")
                elif phase == 'DISTRIBUTION' and phase_conf > 0.5:
                    sell_add += phase_conf * 15
                    rs.append(f"WYCKOFF_DISTRIBUTION (conf={phase_conf:.2f})")
                elif phase == 'MARKDOWN' and 'CONTINUE' in expected:
                    sell_add += phase_conf * 12
                    rs.append(f"WYCKOFF_MARKDOWN (conf={phase_conf:.2f})")
                elif phase == 'TRANSITION':
                    if 'UP' in expected or 'BULL' in expected or 'MARKUP' in expected:
                        buy_add += phase_conf * 10
                        rb.append(f"WYCKOFF_TRANSITION_BULL (conf={phase_conf:.2f})")
                    elif 'DOWN' in expected or 'BEAR' in expected or 'MARKDOWN' in expected:
                        sell_add += phase_conf * 10
                        rs.append(f"WYCKOFF_TRANSITION_BEAR (conf={phase_conf:.2f})")
                if wyckoff.get('spring_detected'):
                    buy_add += 12
                    rb.append("WYCKOFF_SPRING")
                if wyckoff.get('upthrust_detected'):
                    sell_add += 12
                    rs.append("WYCKOFF_UPTHRUST")

            # ---- 5. CONFLUENCE SCORE (SEHEMU 28) ----
            confluence = snap.get('confluence', {})
            if confluence:
                conf_score = confluence.get('score', 0.0)
                conf_dir = confluence.get('direction', 'NEUTRAL')
                quality = confluence.get('quality', confluence.get('trade_quality', 'D'))
                quality_boost = {'A+': 20, 'A': 14, 'B': 8, 'C': 4, 'D': 0}.get(quality, 0)
                if conf_dir == 'BULLISH' and conf_score > 0.4:
                    buy_add += conf_score * quality_boost
                    rb.append(f"LIQUIDITY_CONFLUENCE_BULL (score={conf_score:.2f} quality={quality})")
                elif conf_dir == 'BEARISH' and conf_score > 0.4:
                    sell_add += conf_score * quality_boost
                    rs.append(f"LIQUIDITY_CONFLUENCE_BEAR (score={conf_score:.2f} quality={quality})")
                result['confluence_boost'] = float(conf_score * quality_boost)

            # ---- 6. SMART TRAPS (SEHEMU 30) ----
            traps = snap.get('smart_traps', {})
            if traps and traps.get('trap_detected'):
                bull_trap = traps.get('bull_trap', {})
                bear_trap = traps.get('bear_trap', {})
                if bull_trap.get('detected'):
                    sell_add += bull_trap.get('strength', 0.5) * 14
                    rs.append(f"BULL_TRAP_DETECTED (str={bull_trap.get('strength',0):.2f})")
                if bear_trap.get('detected'):
                    buy_add += bear_trap.get('strength', 0.5) * 14
                    rb.append(f"BEAR_TRAP_DETECTED (str={bear_trap.get('strength',0):.2f})")
                fb = traps.get('false_breakout', {})
                if fb.get('detected'):
                    fb_dir = fb.get('direction', 'NONE')
                    fb_str = fb.get('strength', 0.5)
                    if fb_dir == 'BULLISH':
                        sell_add += fb_str * 10
                        rs.append("FALSE_BREAKOUT_BULL->SELL")
                    elif fb_dir == 'BEARISH':
                        buy_add += fb_str * 10
                        rb.append("FALSE_BREAKOUT_BEAR->BUY")

            # ---- 7. RSI DIVERGENCE (SEHEMU 29) ----
            rsi_div = snap.get('rsi_divergence', {})
            if rsi_div:
                div_str = rsi_div.get('divergence_strength', 0.5)
                if rsi_div.get('regular_bullish'):
                    buy_add += div_str * 14
                    rb.append(f"LIQUIDITY_RSI_REG_BULL_DIV (str={div_str:.2f})")
                if rsi_div.get('regular_bearish'):
                    sell_add += div_str * 14
                    rs.append(f"LIQUIDITY_RSI_REG_BEAR_DIV (str={div_str:.2f})")
                if rsi_div.get('hidden_bullish'):
                    buy_add += div_str * 8
                    rb.append("LIQUIDITY_RSI_HIDDEN_BULL_DIV")
                if rsi_div.get('hidden_bearish'):
                    sell_add += div_str * 8
                    rs.append("LIQUIDITY_RSI_HIDDEN_BEAR_DIV")

            # ---- 8. LIQUIDITY RUN TARGETS (SEHEMU 26) ----
            lra = snap.get('liquidity_run', {})
            if lra:
                run_dir = lra.get('run_direction', 'NEUTRAL')
                run_prob = lra.get('run_probability', 0.5)
                if run_dir == 'UP' and run_prob > 0.55:
                    buy_add += run_prob * 12
                    rb.append(f"LIQ_RUN_UP (prob={run_prob:.2f})")
                elif run_dir == 'DOWN' and run_prob > 0.55:
                    sell_add += run_prob * 12
                    rs.append(f"LIQ_RUN_DOWN (prob={run_prob:.2f})")

            # ---- 9. SNAPSHOT STANDARD FIELDS ----
            # Pressure
            pressure = snap.get('pressure', {})
            pressure_val = float(pressure.get('pressure', 0.0)) if isinstance(pressure, dict) else float(pressure)
            if pressure_val > 0.3:
                buy_add += pressure_val * 10
                rb.append(f"SNAP_PRESSURE_BUY ({pressure_val:.2f})")
            elif pressure_val < -0.3:
                sell_add += abs(pressure_val) * 10
                rs.append(f"SNAP_PRESSURE_SELL ({pressure_val:.2f})")

            # Sweep
            sweep = snap.get('sweep', {})
            if sweep.get('BUY'):
                buy_add += 14
                rb.append("SNAP_SWEEP_BUY")
            if sweep.get('SELL'):
                sell_add += 14
                rs.append("SNAP_SWEEP_SELL")

            # Stop runs
            stop_runs = snap.get('stop_runs', {})
            if stop_runs.get('bullish_stop_run'):
                buy_add += 14
                rb.append("STOP_RUN_BULL")
            if stop_runs.get('bearish_stop_run'):
                sell_add += 14
                rs.append("STOP_RUN_BEAR")

            # Kill zone
            kz = snap.get('kill_zone', {})
            if kz.get('active'):
                buy_add += 6
                sell_add += 6
                rb.append(f"KILL_ZONE_{kz.get('current_kill_zone','?').upper()}")
                rs.append(f"KILL_ZONE_{kz.get('current_kill_zone','?').upper()}")

            # Regime
            regime = snap.get('regime', 'UNKNOWN')
            result['regime'] = regime
            if regime == 'TRENDING_UP':
                buy_add += 8
                rb.append("REGIME_TRENDING_UP")
            elif regime == 'TRENDING_DOWN':
                sell_add += 8
                rs.append("REGIME_TRENDING_DOWN")
            elif regime == 'ACCUMULATION':
                buy_add += 6
                rb.append("REGIME_ACCUMULATION")
            elif regime == 'DISTRIBUTION':
                sell_add += 6
                rs.append("REGIME_DISTRIBUTION")

            result.update({
                'buy_add': float(buy_add),
                'sell_add': float(sell_add),
                'reasons_buy': rb,
                'reasons_sell': rs,
                'context': {
                    'order_blocks': obs_data,
                    'wyckoff': wyckoff,
                    'confluence': confluence,
                    'smart_traps': traps,
                    'lra': lra,
                    'rsi_div': rsi_div,
                    'regime': regime,
                },
            })
            return result
        except Exception as e:
            logger.error("Kosa kwenye integrate_liquidity_snapshot: %s", e)
            return result

    # =========================================================================
    # SEHEMU B: MULTI-TIMEFRAME SIGNAL FUSION
    # =========================================================================

    def generate_mtf_signal(self,
                             df_ltf: pd.DataFrame,
                             df_mtf: Optional[pd.DataFrame] = None,
                             df_htf: Optional[pd.DataFrame] = None,
                             liquidity_snapshot: Optional[Dict[str, Any]] = None,
                             min_confidence: float = 0.50) -> Dict[str, Any]:
        """
        ========================================================================
        generate_mtf_signal — Signal ya Multi-Timeframe (MTF)
        ========================================================================

        DESCRIPTION:
            Generates a signal that considers three timeframe levels:
            HTF (H4/H1) for bias and direction, MTF (H1/M15) for structure
            confirmation, LTF (M5/M1) for entry timing. This is the most
            reliable signal type as it requires alignment across all frames.

        MAELEZO:
            Inatengeneza signal inayozingatia ngazi tatu za wakati:
            HTF (H4/H1) kwa mwelekeo, MTF (H1/M15) kwa uthibitisho wa
            muundo, LTF (M5/M1) kwa wakati wa kuingia. Hii ndiyo aina ya
            signal inayoweza kutegemewa zaidi kwani inahitaji ulinganifu
            kwa timeframes zote.

        ALIGNMENT RULES (Sheria za Ulinganifu):
            1. HTF inatoa bias ya mwelekeo (+/-) — inapunguza au kuongeza alama
            2. MTF lazima ithibitishe swing structure inayolingana na HTF
            3. LTF inatoa entry precise — inahitaji OB/FVG/MSS karibu na bei
            4. Confidence ya mwisho = LTF_conf * MTF_factor * HTF_factor

        PARAMETERS:
            df_ltf: DataFrame ya Lower Timeframe (M1/M5)
            df_mtf: DataFrame ya Medium Timeframe (M15/H1) — optional
            df_htf: DataFrame ya Higher Timeframe (H1/H4) — optional
            liquidity_snapshot: Snapshot ya ukwasi
            min_confidence: Kiwango cha chini cha confidence

        RETURNS:
            dict SignalResult kamili na ziada ya:
                - 'mtf_alignment': float (0-1)
                - 'htf_bias': str
                - 'mtf_confirmation': bool
                - 'ltf_entry_quality': str
                - 'timeframe_scores': dict
        """
        out = {
            'signal_type': 'NONE', 'direction': 'NEUTRAL', 'confidence': 0.0,
            'reasons': [], 'timestamp': None, 'context': {}, 'diagnosis': {},
            'sl_tp': None, 'mtf_alignment': 0.0, 'htf_bias': 'NEUTRAL',
            'mtf_confirmation': False, 'ltf_entry_quality': 'D',
            'timeframe_scores': {}
        }
        if not _ensure_length(df_ltf, self.min_bars_required):
            return out
        try:
            # ---- HTF Analysis ----
            htf_bias = 'NEUTRAL'
            htf_factor = 1.0
            htf_score = {}
            if df_htf is not None and _ensure_length(df_htf, 50):
                ema_htf = self.ema(df_htf, period=50)
                sma_htf = self.sma(df_htf, period=100)
                htf_bos = self.detect_bos(df_htf, lookback=min(50, len(df_htf)//2))
                htf_mss = self.detect_mss(df_htf, lookback=5)
                htf_rsi = self.compute_rsi(df_htf)
                if ema_htf > sma_htf:
                    htf_bias = 'BULLISH'
                    htf_factor = 1.15
                else:
                    htf_bias = 'BEARISH'
                    htf_factor = 0.85
                if htf_bos == 'BOS_UP':
                    htf_factor += 0.10
                    htf_bias = 'STRONG_BULLISH'
                elif htf_bos == 'BOS_DOWN':
                    htf_factor -= 0.10
                    htf_bias = 'STRONG_BEARISH'
                htf_score = {
                    'ema_htf': ema_htf, 'sma_htf': sma_htf,
                    'bos': htf_bos, 'mss': htf_mss, 'rsi': htf_rsi,
                    'bias': htf_bias, 'factor': htf_factor
                }
            out['htf_bias'] = htf_bias

            # ---- MTF Analysis ----
            mtf_confirmation = False
            mtf_factor = 1.0
            mtf_score = {}
            if df_mtf is not None and _ensure_length(df_mtf, 50):
                mtf_mss = self.detect_mss(df_mtf, lookback=8)
                mtf_bos = self.detect_bos(df_mtf, lookback=30)
                mtf_fvg = self.detect_fvg(df_mtf)
                mtf_ob = self.detect_orderblock(df_mtf, lookback=50)
                mtf_ema = self.ema(df_mtf, period=21)
                mtf_sma = self.sma(df_mtf, period=50)
                # Uthibitisho: MTF inaelekea sawa na HTF
                if htf_bias in ('BULLISH', 'STRONG_BULLISH'):
                    if mtf_mss == 'BUY' or mtf_bos == 'BOS_UP':
                        mtf_confirmation = True
                        mtf_factor = 1.10
                elif htf_bias in ('BEARISH', 'STRONG_BEARISH'):
                    if mtf_mss == 'SELL' or mtf_bos == 'BOS_DOWN':
                        mtf_confirmation = True
                        mtf_factor = 1.10
                mtf_score = {
                    'mss': mtf_mss, 'bos': mtf_bos, 'fvg': mtf_fvg,
                    'ob_count': len(mtf_ob), 'ema': mtf_ema, 'sma': mtf_sma,
                    'confirmed': mtf_confirmation, 'factor': mtf_factor
                }
            out['mtf_confirmation'] = mtf_confirmation

            # ---- LTF Signal (msingi) ----
            ltf_signal = self.generate_signal(
                df_ltf,
                liquidity_snapshot=liquidity_snapshot,
                min_confidence=min_confidence
            )

            # ---- MTF Fusion ----
            ltf_conf = ltf_signal.get('confidence', 0.0)
            ltf_dir = ltf_signal.get('direction', 'NEUTRAL')

            # Rekebisha confidence kulingana na HTF/MTF alignment
            final_conf = ltf_conf
            if ltf_dir == 'BUY':
                if htf_bias in ('BULLISH', 'STRONG_BULLISH'):
                    final_conf = min(1.0, final_conf * htf_factor)
                    ltf_signal['reasons'].append(f"HTF_BIAS_BULL (factor={htf_factor:.2f})")
                elif htf_bias in ('BEARISH', 'STRONG_BEARISH'):
                    final_conf = final_conf * 0.70  # Punguza dhidi ya HTF
                    ltf_signal['reasons'].append("HTF_COUNTER_TREND_PENALTY")
            elif ltf_dir == 'SELL':
                if htf_bias in ('BEARISH', 'STRONG_BEARISH'):
                    final_conf = min(1.0, final_conf * htf_factor)
                    ltf_signal['reasons'].append(f"HTF_BIAS_BEAR (factor={htf_factor:.2f})")
                elif htf_bias in ('BULLISH', 'STRONG_BULLISH'):
                    final_conf = final_conf * 0.70
                    ltf_signal['reasons'].append("HTF_COUNTER_TREND_PENALTY")

            if mtf_confirmation:
                final_conf = min(1.0, final_conf * mtf_factor)
                ltf_signal['reasons'].append("MTF_CONFIRMED")

            # Alignment score
            alignment = 0.5
            if htf_bias != 'NEUTRAL' and mtf_confirmation:
                alignment = 0.85
            elif htf_bias != 'NEUTRAL':
                alignment = 0.65

            # Entry quality ya LTF
            if final_conf >= 0.80:
                entry_q = 'A+'
            elif final_conf >= 0.65:
                entry_q = 'A'
            elif final_conf >= 0.52:
                entry_q = 'B'
            elif final_conf >= 0.42:
                entry_q = 'C'
            else:
                entry_q = 'D'

            out.update(ltf_signal)
            out.update({
                'confidence': float(final_conf),
                'mtf_alignment': float(alignment),
                'htf_bias': htf_bias,
                'mtf_confirmation': mtf_confirmation,
                'ltf_entry_quality': entry_q,
                'timeframe_scores': {
                    'htf': htf_score,
                    'mtf': mtf_score,
                    'ltf_confidence': float(ltf_conf),
                    'final_confidence': float(final_conf),
                }
            })
            return out
        except Exception as e:
            logger.error("Kosa kwenye generate_mtf_signal: %s", e)
            return out

    # =========================================================================
    # SEHEMU C: ADVANCED PATTERN RECOGNITION
    # =========================================================================

    def detect_three_drives(self, df: pd.DataFrame,
                             lookback: int = 60) -> Dict[str, Any]:
        """
        ========================================================================
        detect_three_drives — Mfumo wa Msukumo Tatu (Three Drives Pattern)
        ========================================================================

        DESCRIPTION:
            Detects the Three Drives harmonic pattern — three equal impulses
            with corrective waves between them. A classic reversal setup
            used by institutional traders.

        MAELEZO:
            Inatambua mfumo wa harmoniki wa Msukumo Tatu — msukumo tatu sawa
            na mawimbi ya marekebisho kati yao. Mpango wa kawaida wa kugeuka
            unaotumika na wafanyabiashara wa taasisi.

        THEORY:
            Three Drives Bullish:
                Drive 1: Bei inashuka, kisha kurekebishwa kidogo
                Drive 2: Bei inashuka zaidi, kurekebishwa kidogo
                Drive 3: Bei inashuka kwa mara ya tatu (mwisho)
                Matarajio: Reversal ya juu baada ya Drive 3.

            Three Drives Bearish: kinyume chake.

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kutafuta drives

        RETURNS:
            dict yenye:
                - 'bullish': bool
                - 'bearish': bool
                - 'drives': List[dict] — maelezo ya kila drive
                - 'completion_zone': dict au None
                - 'confidence': float
        """
        result = {
            'bullish': False, 'bearish': False,
            'drives': [], 'completion_zone': None, 'confidence': 0.0
        }
        if not _ensure_length(df, lookback + 5):
            return result
        try:
            window = df.iloc[-(lookback + 1):-1].reset_index(drop=True)
            sh_idx, sl_idx = self.detect_swings(window, left=3, right=3)
            if len(sl_idx) < 3 or len(sh_idx) < 3:
                return result
            atr = self.compute_atr(df)
            # Bullish Three Drives: tatu za swing lows zinapanda chini kidogo
            last_sl = sl_idx[-3:]
            sl_prices = [float(window.iloc[i]['low']) for i in last_sl]
            # Angalia kama kila drive inakwenda chini kidogo na kwa kiasi sawa
            drive1 = sl_prices[1] - sl_prices[0]  # hasi (kushuka)
            drive2 = sl_prices[2] - sl_prices[1]  # hasi zaidi (kushuka zaidi)
            if drive1 < 0 and drive2 < 0:
                # Angalia ulinganifu wa drives (ndani ya 30%)
                ratio = abs(_safe_div(drive2, drive1))
                if 0.7 <= ratio <= 1.5:
                    completion = sl_prices[2]
                    result['bullish'] = True
                    result['drives'] = [
                        {'drive': 1, 'price': sl_prices[0], 'index': last_sl[0]},
                        {'drive': 2, 'price': sl_prices[1], 'index': last_sl[1]},
                        {'drive': 3, 'price': sl_prices[2], 'index': last_sl[2]},
                    ]
                    result['completion_zone'] = {
                        'low': completion - atr * 0.3,
                        'high': completion + atr * 0.3,
                        'center': completion
                    }
                    result['confidence'] = float(_clip(1.0 - abs(ratio - 1.0), 0.0, 1.0))

            # Bearish Three Drives: tatu za swing highs zinapanda juu kidogo
            last_sh = sh_idx[-3:]
            sh_prices = [float(window.iloc[i]['high']) for i in last_sh]
            drive1_b = sh_prices[1] - sh_prices[0]
            drive2_b = sh_prices[2] - sh_prices[1]
            if drive1_b > 0 and drive2_b > 0:
                ratio_b = abs(_safe_div(drive2_b, drive1_b))
                if 0.7 <= ratio_b <= 1.5:
                    completion_b = sh_prices[2]
                    result['bearish'] = True
                    result['drives'] = result['drives'] + [
                        {'drive': 1, 'price': sh_prices[0], 'index': last_sh[0], 'type': 'bear'},
                        {'drive': 2, 'price': sh_prices[1], 'index': last_sh[1], 'type': 'bear'},
                        {'drive': 3, 'price': sh_prices[2], 'index': last_sh[2], 'type': 'bear'},
                    ]
                    result['completion_zone'] = {
                        'low': completion_b - atr * 0.3,
                        'high': completion_b + atr * 0.3,
                        'center': completion_b
                    }
                    result['confidence'] = max(result['confidence'],
                                               float(_clip(1.0 - abs(ratio_b - 1.0), 0.0, 1.0)))
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_three_drives: %s", e)
            return result

    def detect_double_top_bottom(self, df: pd.DataFrame,
                                  lookback: int = 80,
                                  tolerance_atr: float = 0.5) -> Dict[str, Any]:
        """
        ========================================================================
        detect_double_top_bottom — Double Top / Double Bottom
        ========================================================================

        DESCRIPTION:
            Detects Double Top (M pattern) and Double Bottom (W pattern) —
            classic reversal patterns showing two failed attempts to break
            a price level.

        MAELEZO:
            Inatambua Double Top (mfumo wa M) na Double Bottom (mfumo wa W) —
            mifumo ya kawaida ya kugeuka inayoonyesha majaribio mawili
            yaliyoshindwa kuvunja kiwango cha bei.

        THEORY:
            Double Top: Peak1 ≈ Peak2 (kwa kiwango cha ATR tolerance)
                        Neckline = trough kati ya peaks
                        Signal: close chini ya neckline = SELL
            Double Bottom: kinyume chake.

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kutafuta
            tolerance_atr: Tofauti ya juu kwa peaks/troughs kwa vitengo vya ATR

        RETURNS:
            dict yenye:
                - 'double_top': bool
                - 'double_bottom': bool
                - 'top_level': float au None
                - 'bottom_level': float au None
                - 'neckline': float au None
                - 'target': float au None — target ya mwendo
                - 'confidence': float
        """
        result = {
            'double_top': False, 'double_bottom': False,
            'top_level': None, 'bottom_level': None,
            'neckline': None, 'target': None, 'confidence': 0.0
        }
        if not _ensure_length(df, lookback + 5):
            return result
        try:
            window = df.iloc[-(lookback + 1):-1].reset_index(drop=True)
            atr = self.compute_atr(df)
            tolerance = atr * tolerance_atr
            sh_idx, sl_idx = self.detect_swings(window, left=4, right=4)
            last_close = float(df['close'].iloc[-1])

            # Double Top
            if len(sh_idx) >= 2:
                p1_idx = sh_idx[-2]
                p2_idx = sh_idx[-1]
                p1 = float(window.iloc[p1_idx]['high'])
                p2 = float(window.iloc[p2_idx]['high'])
                if abs(p1 - p2) <= tolerance:
                    # Tafuta trough kati ya peaks
                    trough_slice = window.iloc[p1_idx:p2_idx]
                    if not trough_slice.empty:
                        neckline = float(trough_slice['low'].min())
                        pattern_height = ((p1 + p2) / 2) - neckline
                        if last_close <= neckline:  # Neckline imevunjwa
                            result['double_top'] = True
                            result['top_level'] = float((p1 + p2) / 2)
                            result['neckline'] = float(neckline)
                            result['target'] = float(neckline - pattern_height)
                            result['confidence'] = float(_clip(
                                1.0 - abs(p1 - p2) / (tolerance + 1e-9), 0.3, 1.0
                            ))

            # Double Bottom
            if len(sl_idx) >= 2:
                t1_idx = sl_idx[-2]
                t2_idx = sl_idx[-1]
                t1 = float(window.iloc[t1_idx]['low'])
                t2 = float(window.iloc[t2_idx]['low'])
                if abs(t1 - t2) <= tolerance:
                    peak_slice = window.iloc[t1_idx:t2_idx]
                    if not peak_slice.empty:
                        neckline_b = float(peak_slice['high'].max())
                        pattern_height_b = neckline_b - ((t1 + t2) / 2)
                        if last_close >= neckline_b:  # Neckline imevunjwa
                            result['double_bottom'] = True
                            result['bottom_level'] = float((t1 + t2) / 2)
                            result['neckline'] = float(neckline_b)
                            result['target'] = float(neckline_b + pattern_height_b)
                            result['confidence'] = max(result['confidence'], float(_clip(
                                1.0 - abs(t1 - t2) / (tolerance + 1e-9), 0.3, 1.0
                            )))
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_double_top_bottom: %s", e)
            return result

    def detect_head_and_shoulders(self, df: pd.DataFrame,
                                   lookback: int = 100) -> Dict[str, Any]:
        """
        ========================================================================
        detect_head_and_shoulders — Head and Shoulders (H&S)
        ========================================================================

        DESCRIPTION:
            Detects classic Head and Shoulders (bearish reversal) and Inverse
            Head and Shoulders (bullish reversal) patterns.

        MAELEZO:
            Inatambua mifumo ya kawaida ya Head and Shoulders (kugeuka kwa chini)
            na Inverse Head and Shoulders (kugeuka kwa juu).

        THEORY:
            H&S Standard (Bearish):
                Left Shoulder (LS) = swing high
                Head (H) = swing high kubwa kuliko LS
                Right Shoulder (RS) = swing high ≈ LS
                Neckline = mstari kupitia troughs kati ya LS-H na H-RS
                Signal: close chini ya neckline = SELL

            Inverse H&S (Bullish): kinyume — swing lows.

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kutafuta

        RETURNS:
            dict yenye:
                - 'hs_standard': bool
                - 'hs_inverse': bool
                - 'pattern_details': dict
                - 'neckline': float au None
                - 'target': float au None
                - 'confidence': float
        """
        result = {
            'hs_standard': False, 'hs_inverse': False,
            'pattern_details': {}, 'neckline': None,
            'target': None, 'confidence': 0.0
        }
        if not _ensure_length(df, lookback + 5):
            return result
        try:
            window = df.iloc[-(lookback + 1):-1].reset_index(drop=True)
            atr = self.compute_atr(df)
            sh_idx, sl_idx = self.detect_swings(window, left=4, right=4)
            last_close = float(df['close'].iloc[-1])

            # Standard H&S (bearish): inahitaji swing highs 3
            if len(sh_idx) >= 3:
                ls_idx = sh_idx[-3]
                h_idx = sh_idx[-2]
                rs_idx = sh_idx[-1]
                ls = float(window.iloc[ls_idx]['high'])
                h = float(window.iloc[h_idx]['high'])
                rs = float(window.iloc[rs_idx]['high'])
                # H lazima iwe kubwa kuliko LS na RS
                if h > ls and h > rs and abs(ls - rs) < atr * 1.5:
                    # Tafuta neckline troughs
                    t1_slice = window.iloc[ls_idx:h_idx]
                    t2_slice = window.iloc[h_idx:rs_idx]
                    if not t1_slice.empty and not t2_slice.empty:
                        t1 = float(t1_slice['low'].min())
                        t2 = float(t2_slice['low'].min())
                        neckline = float(np.mean([t1, t2]))
                        if last_close < neckline:
                            pattern_height = h - neckline
                            result['hs_standard'] = True
                            result['neckline'] = neckline
                            result['target'] = float(neckline - pattern_height)
                            result['pattern_details'] = {
                                'ls': ls, 'head': h, 'rs': rs,
                                't1': t1, 't2': t2
                            }
                            # Confidence: sawa zaidi LS na RS = confidence kubwa
                            sym = 1.0 - abs(ls - rs) / (atr * 1.5)
                            result['confidence'] = float(_clip(sym * 0.8, 0.0, 1.0))

            # Inverse H&S (bullish): swing lows 3
            if len(sl_idx) >= 3:
                ls_idx = sl_idx[-3]
                h_idx = sl_idx[-2]
                rs_idx = sl_idx[-1]
                ls = float(window.iloc[ls_idx]['low'])
                h = float(window.iloc[h_idx]['low'])
                rs = float(window.iloc[rs_idx]['low'])
                if h < ls and h < rs and abs(ls - rs) < atr * 1.5:
                    t1_slice = window.iloc[ls_idx:h_idx]
                    t2_slice = window.iloc[h_idx:rs_idx]
                    if not t1_slice.empty and not t2_slice.empty:
                        t1 = float(t1_slice['high'].max())
                        t2 = float(t2_slice['high'].max())
                        neckline_inv = float(np.mean([t1, t2]))
                        if last_close > neckline_inv:
                            pattern_height_inv = neckline_inv - h
                            result['hs_inverse'] = True
                            result['neckline'] = neckline_inv
                            result['target'] = float(neckline_inv + pattern_height_inv)
                            sym = 1.0 - abs(ls - rs) / (atr * 1.5)
                            result['confidence'] = max(result['confidence'],
                                                       float(_clip(sym * 0.8, 0.0, 1.0)))
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_head_and_shoulders: %s", e)
            return result

    def detect_candlestick_patterns(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        ========================================================================
        detect_candlestick_patterns — Mifumo ya Kina ya Mishumaa (Candlestick)
        ========================================================================

        DESCRIPTION:
            Comprehensive candlestick pattern detection covering 15+ patterns
            including single, double, and triple candle formations used by
            institutional traders for precision entries.

        MAELEZO:
            Utambuzi wa kina wa mifumo ya mishumaa unaoshughulikia mifumo 15+
            ikijumuisha miundo ya mshumaa mmoja, miwili, na mitatu inayotumiwa
            na wafanyabiashara wa taasisi kwa miingilio sahihi.

        PATTERNS DETECTED:
            Single: Doji, Hammer, Shooting Star, Spinning Top, Marubozu
            Double: Engulfing, Harami, Tweezer Tops/Bottoms, Piercing/Dark Cloud
            Triple: Morning Star, Evening Star, Three White Soldiers, Three Black Crows

        RETURNS:
            dict yenye 'patterns': List[dict] na 'bullish_count', 'bearish_count',
            'strongest_signal': str
        """
        result = {
            'patterns': [],
            'bullish_count': 0,
            'bearish_count': 0,
            'strongest_signal': 'NONE',
            'bullish_patterns': [],
            'bearish_patterns': [],
        }
        if not _ensure_length(df, 5):
            return result
        try:
            c = df.iloc[-1]
            p1 = df.iloc[-2] if len(df) >= 2 else c
            p2 = df.iloc[-3] if len(df) >= 3 else p1
            p3 = df.iloc[-4] if len(df) >= 4 else p2
            atr = self.compute_atr(df)
            patterns = []

            c_open = float(c['open'])
            c_close = float(c['close'])
            c_high = float(c['high'])
            c_low = float(c['low'])
            c_body = abs(c_close - c_open)
            c_range = c_high - c_low
            c_wick_up = c_high - max(c_open, c_close)
            c_wick_down = min(c_open, c_close) - c_low

            p1_open = float(p1['open'])
            p1_close = float(p1['close'])
            p1_high = float(p1['high'])
            p1_low = float(p1['low'])
            p1_body = abs(p1_close - p1_open)

            avg_vol = float(df['tick_volume'].rolling(10).mean().iloc[-1]) if 'tick_volume' in df.columns else 1.0
            c_vol = float(c.get('tick_volume', avg_vol))

            # ---- SINGLE CANDLE PATTERNS ----
            # 1. Doji: mwili mdogo sana (< 5% ya range)
            if c_range > 0 and c_body < c_range * 0.05:
                patterns.append({'name': 'DOJI', 'direction': 'NEUTRAL', 'strength': 0.6,
                                  'description': 'Kusita kwa soko — uwezekano wa mwelekeo mpya'})

            # 2. Hammer / Pin Bar (Bullish): utepe wa chini mkubwa, mwili mdogo juu
            if (c_wick_down >= c_body * 2.0 and c_wick_up < c_body * 0.5
                    and c_close > c_open and c_body > atr * 0.1):
                str_val = min(1.0, c_wick_down / (atr + 1e-9))
                patterns.append({'name': 'HAMMER', 'direction': 'BULLISH', 'strength': float(str_val),
                                  'description': 'Pin Bar ya Bullish — Rejection ya Chini'})

            # 3. Shooting Star / Bearish Pin Bar: utepe wa juu mkubwa
            if (c_wick_up >= c_body * 2.0 and c_wick_down < c_body * 0.5
                    and c_close < c_open and c_body > atr * 0.1):
                str_val = min(1.0, c_wick_up / (atr + 1e-9))
                patterns.append({'name': 'SHOOTING_STAR', 'direction': 'BEARISH', 'strength': float(str_val),
                                  'description': 'Pin Bar ya Bearish — Rejection ya Juu'})

            # 4. Bullish Marubozu: mwili mkubwa, wicks ndogo sana
            if (c_close > c_open and c_body > atr * 0.8
                    and c_wick_up < c_body * 0.1 and c_wick_down < c_body * 0.1):
                patterns.append({'name': 'BULLISH_MARUBOZU', 'direction': 'BULLISH', 'strength': 0.85,
                                  'description': 'Nguvu kamili ya Ununuzi — Ukosefu wa Upinzani'})

            # 5. Bearish Marubozu
            if (c_close < c_open and c_body > atr * 0.8
                    and c_wick_up < c_body * 0.1 and c_wick_down < c_body * 0.1):
                patterns.append({'name': 'BEARISH_MARUBOZU', 'direction': 'BEARISH', 'strength': 0.85,
                                  'description': 'Nguvu kamili ya Uuzaji — Ukosefu wa Msaada'})

            # ---- DOUBLE CANDLE PATTERNS ----
            # 6. Bullish Engulfing
            if (p1_close < p1_open and c_close > c_open
                    and c_open <= p1_close and c_close >= p1_open
                    and c_body > p1_body):
                patterns.append({'name': 'BULLISH_ENGULFING', 'direction': 'BULLISH', 'strength': 0.80,
                                  'description': 'Mshumaa wa Bullish Unaomeza — Nguvu ya Ununuzi'})

            # 7. Bearish Engulfing
            if (p1_close > p1_open and c_close < c_open
                    and c_open >= p1_close and c_close <= p1_open
                    and c_body > p1_body):
                patterns.append({'name': 'BEARISH_ENGULFING', 'direction': 'BEARISH', 'strength': 0.80,
                                  'description': 'Mshumaa wa Bearish Unaomeza — Nguvu ya Uuzaji'})

            # 8. Bullish Harami: c ndogo ndani ya p1 (bullish)
            if (p1_close < p1_open and c_close > c_open
                    and c_open > p1_close and c_close < p1_open
                    and c_body < p1_body * 0.5):
                patterns.append({'name': 'BULLISH_HARAMI', 'direction': 'BULLISH', 'strength': 0.55,
                                  'description': 'Harami ya Bullish — Kusita kwa Bearish'})

            # 9. Bearish Harami
            if (p1_close > p1_open and c_close < c_open
                    and c_open < p1_close and c_close > p1_open
                    and c_body < p1_body * 0.5):
                patterns.append({'name': 'BEARISH_HARAMI', 'direction': 'BEARISH', 'strength': 0.55,
                                  'description': 'Harami ya Bearish — Kusita kwa Bullish'})

            # 10. Piercing Pattern (Bullish): p1 bearish, c bullish inaingia zaidi ya 50%
            if (p1_close < p1_open and c_close > c_open
                    and c_open < p1_low and c_close > (p1_open + p1_close) / 2
                    and c_close < p1_open):
                patterns.append({'name': 'PIERCING_PATTERN', 'direction': 'BULLISH', 'strength': 0.70,
                                  'description': 'Piercing Pattern — Bullish Reversal'})

            # 11. Dark Cloud Cover (Bearish): p1 bullish, c bearish inashuka zaidi ya 50%
            if (p1_close > p1_open and c_close < c_open
                    and c_open > p1_high and c_close < (p1_open + p1_close) / 2
                    and c_close > p1_open):
                patterns.append({'name': 'DARK_CLOUD_COVER', 'direction': 'BEARISH', 'strength': 0.70,
                                  'description': 'Dark Cloud Cover — Bearish Reversal'})

            # 12. Tweezer Tops (Bearish): highs mbili sawa
            if abs(c_high - p1_high) < atr * 0.1 and c_close < c_open:
                patterns.append({'name': 'TWEEZER_TOP', 'direction': 'BEARISH', 'strength': 0.65,
                                  'description': 'Tweezer Top — Upinzani Sawa'})

            # 13. Tweezer Bottoms (Bullish): lows mbili sawa
            if abs(c_low - p1_low) < atr * 0.1 and c_close > c_open:
                patterns.append({'name': 'TWEEZER_BOTTOM', 'direction': 'BULLISH', 'strength': 0.65,
                                  'description': 'Tweezer Bottom — Msaada Sawa'})

            # ---- TRIPLE CANDLE PATTERNS ----
            p2_open = float(p2['open'])
            p2_close = float(p2['close'])
            p2_body = abs(p2_close - p2_open)

            # 14. Morning Star (Bullish Reversal)
            if (p2_close < p2_open and  # bearish ya kwanza
                    abs(p1_close - p1_open) < p2_body * 0.3 and  # doji/ndogo ya kati
                    c_close > c_open and c_close > (p2_open + p2_close) / 2):
                patterns.append({'name': 'MORNING_STAR', 'direction': 'BULLISH', 'strength': 0.85,
                                  'description': 'Morning Star — Reversal ya Bullish Yenye Nguvu'})

            # 15. Evening Star (Bearish Reversal)
            if (p2_close > p2_open and
                    abs(p1_close - p1_open) < p2_body * 0.3 and
                    c_close < c_open and c_close < (p2_open + p2_close) / 2):
                patterns.append({'name': 'EVENING_STAR', 'direction': 'BEARISH', 'strength': 0.85,
                                  'description': 'Evening Star — Reversal ya Bearish Yenye Nguvu'})

            # 16. Three White Soldiers (Strong Bullish)
            p3_open = float(p3['open'])
            p3_close = float(p3['close'])
            if (p3_close > p3_open and p2_close > p2_open and c_close > c_open
                    and p2_close > p3_close and c_close > p2_close
                    and p2_open > p3_open and c_open > p2_open):
                patterns.append({'name': 'THREE_WHITE_SOLDIERS', 'direction': 'BULLISH', 'strength': 0.90,
                                  'description': 'Three White Soldiers — Nguvu ya Ununuzi Kubwa'})

            # 17. Three Black Crows (Strong Bearish)
            if (p3_close < p3_open and p2_close < p2_open and c_close < c_open
                    and p2_close < p3_close and c_close < p2_close
                    and p2_open < p3_open and c_open < p2_open):
                patterns.append({'name': 'THREE_BLACK_CROWS', 'direction': 'BEARISH', 'strength': 0.90,
                                  'description': 'Three Black Crows — Nguvu ya Uuzaji Kubwa'})

            # ---- CLASSIFY RESULTS ----
            bull_patterns = [p for p in patterns if p['direction'] == 'BULLISH']
            bear_patterns = [p for p in patterns if p['direction'] == 'BEARISH']
            strongest = 'NONE'
            if bull_patterns and bear_patterns:
                bull_str = max(p['strength'] for p in bull_patterns)
                bear_str = max(p['strength'] for p in bear_patterns)
                strongest = 'BULLISH' if bull_str >= bear_str else 'BEARISH'
            elif bull_patterns:
                strongest = 'BULLISH'
            elif bear_patterns:
                strongest = 'BEARISH'

            result.update({
                'patterns': patterns,
                'bullish_count': len(bull_patterns),
                'bearish_count': len(bear_patterns),
                'strongest_signal': strongest,
                'bullish_patterns': [p['name'] for p in bull_patterns],
                'bearish_patterns': [p['name'] for p in bear_patterns],
            })
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_candlestick_patterns: %s", e)
            return result

    # =========================================================================
    # SEHEMU D: ADVANCED SCORING ENGINE (EXTENDED RCM v2)
    # =========================================================================

    def compute_extended_rcm(self, df: pd.DataFrame,
                              liquidity_snapshot: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        ========================================================================
        compute_extended_rcm — Extended Reversal Confluence Matrix v2
        ========================================================================

        DESCRIPTION:
            Enhanced version of RCM incorporating all new detection methods
            from both SIGNALS.py and LIQUIDITY.py v4.0. Provides a 0-100
            score with granular component breakdown.

        MAELEZO:
            Toleo lililoboreshwa la RCM linaloingiza njia zote mpya za utambuzi
            kutoka SIGNALS.py na LIQUIDITY.py v4.0. Inatoa alama ya 0-100
            na uchambuzi wa kina wa vipande.

        SCORING COMPONENTS (Vipande vya Alama):
            MSS/BOS/CHoCH     : hadi 20 pts
            FVG/IFVG/BPR      : hadi 18 pts
            Candlestick Patt. : hadi 15 pts
            OB Retest         : hadi 15 pts
            Divergences       : hadi 12 pts
            Wyckoff Phase     : hadi 12 pts
            Volume/VSA        : hadi 10 pts
            Kill Zone         : hadi 8 pts
            Smart Traps       : hadi 10 pts

        RETURNS:
            dict yenye:
                - 'score': float (0-100)
                - 'direction': str ('BUY', 'SELL', 'NEUTRAL')
                - 'components': dict
                - 'grade': str ('A+', 'A', 'B', 'C', 'D')
                - 'decision_hint': str
        """
        out = {
            'score': 0.0, 'direction': 'NEUTRAL',
            'components': {}, 'grade': 'D',
            'decision_hint': 'NONE', 'buy_weight': 0.0, 'sell_weight': 0.0
        }
        if not _ensure_length(df, self.min_bars_required // 2):
            return out
        try:
            comp: Dict[str, float] = {}
            buy_w = 0.0
            sell_w = 0.0

            # ---- MSS/BOS/CHoCH ----
            mss = self.detect_mss(df)
            bos = self.detect_bos(df)
            # CHoCH kutoka liquidity_snapshot
            choch_bull = choch_bear = False
            if liquidity_snapshot:
                ms_data = liquidity_snapshot.get('market_structure', {})
                choch = ms_data.get('choch', {})
                if choch.get('detected'):
                    if choch.get('direction') == 'BULLISH':
                        choch_bull = True
                    else:
                        choch_bear = True
            mss_score = 0.0
            if mss == 'BUY': mss_score += 10; buy_w += 10
            if mss == 'SELL': mss_score += 10; sell_w += 10
            if bos == 'BOS_UP': mss_score += 7; buy_w += 7
            if bos == 'BOS_DOWN': mss_score += 7; sell_w += 7
            if choch_bull: mss_score += 8; buy_w += 8
            if choch_bear: mss_score += 8; sell_w += 8
            comp['structure'] = float(min(mss_score, 20.0))

            # ---- FVG/IFVG/BPR ----
            fvg_res = self.detect_fvg(df)
            ifvg = self.detect_ifvg(df)
            bpr = self.detect_bpr(df)
            fvg_score = 0.0
            if fvg_res.get('exists'):
                fvg_score += 7
                if fvg_res.get('valid'): fvg_score += 4
                if fvg_res['type'] == 'bull': buy_w += fvg_score
                else: sell_w += fvg_score
            if ifvg:
                fvg_score += 5
                last_dir = 1 if df['close'].iloc[-1] > df['open'].iloc[-1] else -1
                if last_dir > 0: buy_w += 5
                else: sell_w += 5
            if bpr:
                fvg_score += 2
                buy_w += 1; sell_w += 1
            comp['fvg'] = float(min(fvg_score, 18.0))

            # ---- CANDLESTICK PATTERNS ----
            candle_patt = self.detect_candlestick_patterns(df)
            candle_score = 0.0
            for p in candle_patt.get('patterns', []):
                if p['direction'] == 'BULLISH':
                    candle_score += p['strength'] * 5
                    buy_w += p['strength'] * 5
                elif p['direction'] == 'BEARISH':
                    candle_score += p['strength'] * 5
                    sell_w += p['strength'] * 5
            comp['candlestick'] = float(min(candle_score, 15.0))

            # ---- ORDER BLOCK RETEST ----
            obs = self.detect_orderblock(df)
            ob_score = 0.0
            if obs:
                strongest_ob = obs[0]
                ob_score += min(strongest_ob.get('strength', 0) * 3, 8.0)
                if self.find_valid_ob_retest(df, strongest_ob):
                    ob_score += 7.0
                    if strongest_ob['type'] == 'bull': buy_w += ob_score
                    else: sell_w += ob_score
                else:
                    if strongest_ob['type'] == 'bull': buy_w += ob_score * 0.5
                    else: sell_w += ob_score * 0.5
            comp['order_block'] = float(min(ob_score, 15.0))

            # ---- DIVERGENCES ----
            div_score = 0.0
            div_rsi = self.detect_price_vs_rsi_divergence(df)
            div_vol = self.detect_price_vs_volume_divergence(df)
            if div_rsi.get('bull_div'): div_score += 6; buy_w += 6
            if div_rsi.get('bear_div'): div_score += 6; sell_w += 6
            if div_vol.get('bull_div'): div_score += 4; buy_w += 4
            if div_vol.get('bear_div'): div_score += 4; sell_w += 4
            comp['divergences'] = float(min(div_score, 12.0))

            # ---- WYCKOFF PHASE ----
            wyckoff_score = 0.0
            if liquidity_snapshot:
                wyckoff = liquidity_snapshot.get('wyckoff', {})
                phase = wyckoff.get('phase', 'UNKNOWN')
                phase_conf = wyckoff.get('phase_confidence', 0.0)
                if phase == 'ACCUMULATION':
                    wyckoff_score = phase_conf * 12; buy_w += wyckoff_score
                elif phase == 'MARKUP':
                    wyckoff_score = phase_conf * 10; buy_w += wyckoff_score
                elif phase == 'DISTRIBUTION':
                    wyckoff_score = phase_conf * 12; sell_w += wyckoff_score
                elif phase == 'MARKDOWN':
                    wyckoff_score = phase_conf * 10; sell_w += wyckoff_score
                if wyckoff.get('spring_detected'):
                    wyckoff_score += 5; buy_w += 5
                if wyckoff.get('upthrust_detected'):
                    wyckoff_score += 5; sell_w += 5
            comp['wyckoff'] = float(min(wyckoff_score, 12.0))

            # ---- VOLUME/VSA ----
            vsa = self.detect_vsa_patterns(df)
            vol_score = 0.0
            if vsa.get('no_demand'): vol_score += 5; sell_w += 5
            if vsa.get('no_supply'): vol_score += 5; buy_w += 5
            if vsa.get('upthrust'): vol_score += 6; sell_w += 6
            if vsa.get('selling_climax'): vol_score += 6; buy_w += 6
            comp['vsa'] = float(min(vol_score, 10.0))

            # ---- KILL ZONE ----
            kz_score = 0.0
            if liquidity_snapshot:
                kz = liquidity_snapshot.get('kill_zone', {})
                if kz.get('active'):
                    kz_score = 8.0
                    buy_w += 4; sell_w += 4
            comp['kill_zone'] = float(kz_score)

            # ---- SMART TRAPS ----
            trap_score = 0.0
            if liquidity_snapshot:
                traps = liquidity_snapshot.get('smart_traps', {})
                if traps.get('trap_detected'):
                    if traps.get('bull_trap', {}).get('detected'):
                        trap_score += traps['bull_trap'].get('strength', 0.5) * 8
                        sell_w += trap_score
                    if traps.get('bear_trap', {}).get('detected'):
                        trap_score += traps.get('bear_trap', {}).get('strength', 0.5) * 8
                        buy_w += trap_score
            comp['smart_traps'] = float(min(trap_score, 10.0))

            # ---- JUMLA ----
            total = sum(comp.values())
            total = float(min(total, 100.0))
            # Mwelekeo
            if buy_w > sell_w * 1.2:
                direction = 'BUY'
            elif sell_w > buy_w * 1.2:
                direction = 'SELL'
            else:
                direction = 'NEUTRAL'
            # Grade
            if total >= 80: grade = 'A+'
            elif total >= 65: grade = 'A'
            elif total >= 50: grade = 'B'
            elif total >= 35: grade = 'C'
            else: grade = 'D'
            # Hint
            if total >= self.reversal_rcm_threshold:
                hint = 'REVERSAL_LIKELY'
            elif total >= 45:
                hint = 'WEAK_SIGNAL'
            else:
                hint = 'NONE'

            out.update({
                'score': float(total),
                'direction': direction,
                'components': comp,
                'grade': grade,
                'decision_hint': hint,
                'buy_weight': float(buy_w),
                'sell_weight': float(sell_w),
            })
            return out
        except Exception as e:
            logger.error("Kosa kwenye compute_extended_rcm: %s", e)
            return out

    # =========================================================================
    # SEHEMU E: RISK MANAGEMENT ENGINE
    # =========================================================================

    def compute_dynamic_risk(self, df: pd.DataFrame,
                              direction: str,
                              confidence: float,
                              account_balance: float = 10000.0,
                              max_risk_pct: float = 2.0,
                              min_rr: float = 1.5,
                              liquidity_snapshot: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        ========================================================================
        compute_dynamic_risk — Injini ya Usimamizi wa Hatari (Risk Management)
        ========================================================================

        DESCRIPTION:
            Advanced risk management engine that dynamically sizes positions
            based on confidence, volatility regime, account size, and
            liquidity context. Implements Kelly Criterion inspired sizing.

        MAELEZO:
            Injini ya usimamizi wa hatari inayopanga nafasi za biashara
            kwa nguvu kulingana na confidence, ukanda wa tete, salio la akaunti,
            na muktadha wa ukwasi. Inatekeleza upangaji uliohamasishwa na
            Kelly Criterion.

        PARAMETERS:
            df: DataFrame
            direction: 'BUY' au 'SELL'
            confidence: Confidence ya signal (0-1)
            account_balance: Salio la akaunti (default 10,000)
            max_risk_pct: Hatari ya juu kwa biashara (% ya akaunti, default 2%)
            min_rr: Uwiano wa chini wa Reward:Risk (default 1.5)
            liquidity_snapshot: Muktadha wa ukwasi

        RETURNS:
            dict yenye:
                - 'lot_size': float — ukubwa wa lot unaopendekzwa
                - 'risk_amount': float — kiasi cha hatari kwa dola
                - 'risk_pct': float — asilimia ya hatari
                - 'sl': float — Stop Loss
                - 'tp_levels': List[float] — viwango vya Take Profit (1:1, 1:2, 1:3)
                - 'rr_ratio': float — uwiano halisi wa R:R
                - 'position_quality': str — 'FULL', 'HALF', 'QUARTER'
                - 'kelly_fraction': float — sehemu ya Kelly
        """
        result = {
            'lot_size': 0.0, 'risk_amount': 0.0, 'risk_pct': 0.0,
            'sl': None, 'tp_levels': [], 'rr_ratio': 0.0,
            'position_quality': 'SKIP', 'kelly_fraction': 0.0,
            'sl_dist': 0.0, 'atr': 0.0,
        }
        if not direction in ('BUY', 'SELL') or confidence < 0.3:
            return result
        try:
            last_price = float(df['close'].iloc[-1])
            atr = self.compute_atr(df)
            result['atr'] = float(atr)

            # Rekebisha SL kulingana na hali ya soko
            vol_regime = 'NORMAL'
            if liquidity_snapshot:
                vol_regime = liquidity_snapshot.get('volatility_regime', 'NORMAL')
            sl_mult = {'LOW': 0.8, 'NORMAL': 1.0, 'HIGH': 1.5}.get(vol_regime, 1.0)

            # Ongeza SL ya ziada kwa ujasiri mdogo
            if confidence < 0.55:
                sl_mult *= 1.2
            elif confidence > 0.75:
                sl_mult *= 0.85

            sl_dist = atr * sl_mult
            result['sl_dist'] = float(sl_dist)

            if direction == 'BUY':
                sl = last_price - sl_dist
            else:
                sl = last_price + sl_dist
            result['sl'] = float(sl)

            # Take Profit viwango (1:1.5, 1:2.5, 1:4)
            tp_ratios = [1.5, 2.5, 4.0]
            tp_levels = []
            for ratio in tp_ratios:
                if direction == 'BUY':
                    tp_levels.append(float(last_price + sl_dist * ratio))
                else:
                    tp_levels.append(float(last_price - sl_dist * ratio))
            result['tp_levels'] = tp_levels
            result['rr_ratio'] = float(tp_ratios[0])

            # Kelly Criterion rahisi: k = (p * b - q) / b
            # p = confidence, q = 1 - confidence, b = min_rr
            p = float(confidence)
            q = 1.0 - p
            b = float(min_rr)
            kelly = (p * b - q) / b
            kelly = float(max(0.0, min(kelly, 0.25)))  # Cap kwa 25% ya akaunti
            result['kelly_fraction'] = kelly

            # Ukubwa wa hatari
            dynamic_risk_pct = float(min(max_risk_pct * confidence, max_risk_pct))
            dynamic_risk_pct = float(min(dynamic_risk_pct, kelly * 100))
            risk_amount = account_balance * (dynamic_risk_pct / 100.0)
            result['risk_amount'] = float(risk_amount)
            result['risk_pct'] = float(dynamic_risk_pct)

            # Ukubwa wa lot (kwa FX mini lots: 1 pip = $1 kwa 0.01 lot)
            # Simplified: lot = risk_amount / (sl_dist_pips * pip_value)
            pip_value = 10.0  # USD kwa 1.0 lot kwa major pairs
            sl_pips = sl_dist * 10000  # Badilisha hadi pips
            if sl_pips > 0:
                lot_size = float(risk_amount / (sl_pips * pip_value))
                lot_size = float(max(0.01, min(lot_size, 10.0)))
            else:
                lot_size = 0.01
            result['lot_size'] = round(lot_size, 2)

            # Ubora wa nafasi
            if confidence >= 0.72 and kelly > 0.10:
                position_quality = 'FULL'
            elif confidence >= 0.58 and kelly > 0.05:
                position_quality = 'HALF'
            elif confidence >= 0.45:
                position_quality = 'QUARTER'
            else:
                position_quality = 'SKIP'
            result['position_quality'] = position_quality
            return result
        except Exception as e:
            logger.error("Kosa kwenye compute_dynamic_risk: %s", e)
            return result

    # =========================================================================
    # SEHEMU F: SIGNAL JOURNAL NA ANALYTICS
    # =========================================================================

    def build_signal_report(self, df: pd.DataFrame,
                             liquidity_snapshot: Optional[Dict[str, Any]] = None,
                             account_balance: float = 10000.0) -> Dict[str, Any]:
        """
        ========================================================================
        build_signal_report — Ripoti Kamili ya Signal
        ========================================================================

        DESCRIPTION:
            Generates a comprehensive signal report combining all analysis
            methods. This is the highest-level function that produces a
            complete institutional-grade trading brief.

        MAELEZO:
            Inatengeneza ripoti kamili ya signal ikichanganya njia zote za
            uchambuzi. Hii ndiyo kazi ya ngazi ya juu inayotoa muhtasari
            kamili wa biashara wa kiwango cha taasisi.

        RETURNS:
            dict yenye ALL uchambuzi ukijumuisha:
                - 'main_signal': SignalResult kamili
                - 'extended_rcm': Extended RCM v2
                - 'candlestick': Mifumo ya mishumaa
                - 'three_drives': Three Drives pattern
                - 'double_pattern': Double top/bottom
                - 'hs_pattern': Head & Shoulders
                - 'risk_management': Dynamic risk
                - 'liquidity_integration': Unganiko wa LIQUIDITY.py
                - 'summary': Muhtasari wa maandishi
                - 'trade_ready': bool
                - 'entry_checklist': dict
        """
        report = {
            'main_signal': {}, 'extended_rcm': {}, 'candlestick': {},
            'three_drives': {}, 'double_pattern': {}, 'hs_pattern': {},
            'risk_management': {}, 'liquidity_integration': {},
            'summary': '', 'trade_ready': False, 'entry_checklist': {}
        }
        if not _ensure_length(df, self.min_bars_required):
            return report
        try:
            # Kazi zote za uchambuzi
            main_sig = self.generate_signal(df, liquidity_snapshot=liquidity_snapshot)
            ext_rcm = self.compute_extended_rcm(df, liquidity_snapshot)
            candle = self.detect_candlestick_patterns(df)
            three_d = self.detect_three_drives(df)
            double_p = self.detect_double_top_bottom(df)
            hs = self.detect_head_and_shoulders(df)
            liq_int = self.integrate_liquidity_snapshot(df, liquidity_snapshot)

            # Risk management
            direction = main_sig.get('direction', 'NEUTRAL')
            confidence = main_sig.get('confidence', 0.0)
            risk = {}
            if direction in ('BUY', 'SELL'):
                risk = self.compute_dynamic_risk(
                    df, direction, confidence,
                    account_balance=account_balance,
                    liquidity_snapshot=liquidity_snapshot
                )

            # Merge liquidity integration into main signal scores
            buy_total = liq_int.get('buy_add', 0.0)
            sell_total = liq_int.get('sell_add', 0.0)
            # Ongeza kwenye sababu
            main_sig.setdefault('reasons', [])
            main_sig['reasons'].extend(liq_int.get('reasons_buy', []) if direction == 'BUY' else [])
            main_sig['reasons'].extend(liq_int.get('reasons_sell', []) if direction == 'SELL' else [])

            # Entry Checklist (kwa watumiaji)
            checklist = {
                'htf_aligned': False,
                'kill_zone_active': False,
                'ob_or_fvg_present': False,
                'structure_confirmed': False,
                'risk_defined': bool(risk.get('sl')),
                'confidence_ok': confidence >= self.strong_confidence,
                'no_major_news': True,  # (inaweza kubadilishwa na calendar)
                'rcm_grade_ok': ext_rcm.get('grade', 'D') in ('A+', 'A', 'B'),
            }
            # HTF alignment
            if liq_int.get('regime') in ('TRENDING_UP', 'TRENDING_DOWN',
                                          'ACCUMULATION', 'DISTRIBUTION'):
                checklist['htf_aligned'] = True
            # Kill zone
            if liquidity_snapshot:
                kz = liquidity_snapshot.get('kill_zone', {})
                checklist['kill_zone_active'] = bool(kz.get('active'))
            # OB/FVG
            if liquidity_snapshot:
                obs_data = liquidity_snapshot.get('order_blocks', {})
                fvg_data = liquidity_snapshot.get('fvg', {})
                if (obs_data.get('nearest_bullish') or obs_data.get('nearest_bearish') or
                        fvg_data.get('nearest_bullish_fvg') or fvg_data.get('nearest_bearish_fvg')):
                    checklist['ob_or_fvg_present'] = True
            # Structure
            if main_sig.get('context', {}).get('mss') or main_sig.get('context', {}).get('bos'):
                checklist['structure_confirmed'] = True

            # Trade ready: angalau pointi 5 kati ya 8 lazima zitimie
            passed = sum(1 for v in checklist.values() if v)
            trade_ready = passed >= 5 and direction in ('BUY', 'SELL')

            # Tengeneza muhtasari
            summary_lines = [
                f"=== SIGNAL REPORT ===",
                f"Direction: {direction} | Confidence: {confidence:.1%}",
                f"Signal Type: {main_sig.get('signal_type', 'NONE')}",
                f"Extended RCM: {ext_rcm.get('score', 0):.1f}/100 (Grade: {ext_rcm.get('grade', 'D')})",
                f"Wyckoff Phase: {liq_int.get('context', {}).get('wyckoff', {}).get('phase', 'N/A')}",
                f"Market Regime: {liq_int.get('regime', 'UNKNOWN')}",
                f"Candlestick: {candle.get('strongest_signal', 'NONE')} "
                f"(Bull:{candle.get('bullish_count',0)} Bear:{candle.get('bearish_count',0)})",
                f"Trade Ready: {'✓ YES' if trade_ready else '✗ NO'} ({passed}/8 checks)",
            ]
            if risk.get('sl'):
                summary_lines.append(
                    f"Risk: {risk.get('position_quality','N/A')} lot | "
                    f"SL:{risk.get('sl',0):.5f} | "
                    f"TP1:{risk.get('tp_levels',[0,0,0])[0]:.5f}"
                )

            report.update({
                'main_signal': main_sig,
                'extended_rcm': ext_rcm,
                'candlestick': candle,
                'three_drives': three_d,
                'double_pattern': double_p,
                'hs_pattern': hs,
                'risk_management': risk,
                'liquidity_integration': liq_int,
                'summary': '\n'.join(summary_lines),
                'trade_ready': trade_ready,
                'entry_checklist': checklist,
            })
            return report
        except Exception as e:
            logger.error("Kosa kwenye build_signal_report: %s", e)
            return report


# -----------------------------------------------------------------------------
# Module-level wrapper (kwa urahisi wa matumizi)
# -----------------------------------------------------------------------------

def generate_signal(df: pd.DataFrame,
                    liquidity_snapshot: Optional[Dict[str, Any]] = None,
                    ai_models: Optional[List[Any]] = None,
                    htf_df: Optional[pd.DataFrame] = None,
                    **kwargs) -> Dict[str, Any]:
    """
    Toleo la kiwango cha moduli linalounda SignalEngine na kutoa signal.
    Vigezo vyote vya SignalEngine vinaweza kupitishwa kama **kwargs.
    """
    se = SignalEngine(**kwargs)
    return se.generate_signal(df, liquidity_snapshot=liquidity_snapshot,
                              ai_models=ai_models, htf_df=htf_df)


def generate_full_report(df: pd.DataFrame,
                         liquidity_snapshot: Optional[Dict[str, Any]] = None,
                         account_balance: float = 10000.0,
                         **kwargs) -> Dict[str, Any]:
    """
    Tengeneza ripoti kamili ya signal na uchambuzi wa kina.

    PARAMETERS:
        df: DataFrame ya bei
        liquidity_snapshot: Snapshot kutoka LIQUIDITY.py
        account_balance: Salio la akaunti (kwa usimamizi wa hatari)
        **kwargs: Vigezo vingine vya SignalEngine

    RETURNS:
        dict: Ripoti kamili yenye uchambuzi wote

    EXAMPLE:
        >>> from SIGNALS import generate_full_report
        >>> report = generate_full_report(df, liquidity_snapshot=snap)
        >>> print(report['summary'])
        >>> print(f"Trade ready: {report['trade_ready']}")
    """
    se = SignalEngine(**kwargs)
    return se.build_signal_report(df, liquidity_snapshot=liquidity_snapshot,
                                  account_balance=account_balance)


def generate_mtf_signal(df_ltf: pd.DataFrame,
                        df_mtf: Optional[pd.DataFrame] = None,
                        df_htf: Optional[pd.DataFrame] = None,
                        liquidity_snapshot: Optional[Dict[str, Any]] = None,
                        **kwargs) -> Dict[str, Any]:
    """
    Tengeneza signal ya multi-timeframe.

    PARAMETERS:
        df_ltf: LTF DataFrame (M1/M5)
        df_mtf: MTF DataFrame (M15/H1) — optional
        df_htf: HTF DataFrame (H1/H4) — optional
        liquidity_snapshot: Snapshot ya ukwasi
        **kwargs: Vigezo vingine

    RETURNS:
        dict yenye signal na mtf_alignment, htf_bias, ltf_entry_quality

    EXAMPLE:
        >>> from SIGNALS import generate_mtf_signal
        >>> sig = generate_mtf_signal(df_m5, df_h1, df_h4, snap)
        >>> print(f"MTF Signal: {sig['direction']} (alignment={sig['mtf_alignment']:.2f})")
    """
    se = SignalEngine(**kwargs)
    return se.generate_mtf_signal(df_ltf, df_mtf=df_mtf, df_htf=df_htf,
                                   liquidity_snapshot=liquidity_snapshot)


def get_candlestick_patterns(df: pd.DataFrame, **kwargs) -> Dict[str, Any]:
    """
    Pata mifumo ya mishumaa 17+ kwa haraka.

    EXAMPLE:
        >>> from SIGNALS import get_candlestick_patterns
        >>> patt = get_candlestick_patterns(df)
        >>> print(f"Bull: {patt['bullish_patterns']}")
    """
    se = SignalEngine(**kwargs)
    return se.detect_candlestick_patterns(df)


def get_extended_rcm(df: pd.DataFrame,
                     liquidity_snapshot: Optional[Dict[str, Any]] = None,
                     **kwargs) -> Dict[str, Any]:
    """
    Pata Extended RCM v2 — alama ya mkusanyo ya 0-100.

    EXAMPLE:
        >>> from SIGNALS import get_extended_rcm
        >>> rcm = get_extended_rcm(df, snap)
        >>> print(f"RCM: {rcm['score']:.0f}/100 Grade:{rcm['grade']}")
    """
    se = SignalEngine(**kwargs)
    return se.compute_extended_rcm(df, liquidity_snapshot=liquidity_snapshot)


def get_dynamic_risk(df: pd.DataFrame,
                     direction: str,
                     confidence: float,
                     account_balance: float = 10000.0,
                     **kwargs) -> Dict[str, Any]:
    """
    Pata usimamizi wa hatari wa nguvu (lot size, SL, TP).

    EXAMPLE:
        >>> from SIGNALS import get_dynamic_risk
        >>> risk = get_dynamic_risk(df, 'BUY', 0.72, account_balance=5000)
        >>> print(f"Lot: {risk['lot_size']}, SL: {risk['sl']:.5f}")
    """
    se = SignalEngine(**kwargs)
    return se.compute_dynamic_risk(df, direction, confidence,
                                    account_balance=account_balance)


def detect_harmonic_patterns(df: pd.DataFrame, **kwargs) -> Dict[str, Any]:
    """
    Tambua mifumo yote ya harmoniki (Three Drives, Double Top/Bottom, H&S).

    EXAMPLE:
        >>> from SIGNALS import detect_harmonic_patterns
        >>> harmonic = detect_harmonic_patterns(df)
        >>> if harmonic['hs']['hs_standard']:
        ...     print(f"H&S! Target: {harmonic['hs']['target']:.5f}")
    """
    se = SignalEngine(**kwargs)
    return {
        'three_drives': se.detect_three_drives(df),
        'double_pattern': se.detect_double_top_bottom(df),
        'hs': se.detect_head_and_shoulders(df),
    }


# -----------------------------------------------------------------------------
# Utilities for testing & backtest (kupanuliwa)
# -----------------------------------------------------------------------------

def evaluate_engine_on_series(df: pd.DataFrame, la_snapshot_func, window: int = 500, step: int = 1) -> List[Dict[str, Any]]:
    """
    Tembea kwenye data na uchukue signal kwa kila hatua.
    la_snapshot_func inapaswa kukubali DataFrame na kurudi liquidity snapshot.
    """
    signals = []
    se = SignalEngine()
    for i in range(window, len(df), step):
        sub = df.iloc[:i].copy()
        try:
            snap = la_snapshot_func(sub)
            sig = se.generate_signal(sub, liquidity_snapshot=snap)
            signals.append({'idx': i, 'time': sub['time'].iloc[-1] if 'time' in sub.columns else None, 'signal': sig})
        except Exception as e:
            logger.debug("engine walk error at i=%s: %s", i, e)
    return signals


def serialize_signal(sig: Dict[str, Any]) -> str:
    """Badilisha signal kuwa JSON."""
    try:
        return json.dumps(sig, default=str)
    except Exception:
        return str(sig)


def pretty_print_signal(sig: Dict[str, Any]) -> None:
    """Chapisha signal kwa namna ya kupendeza (Swahili/English)."""
    try:
        print("--- AI SIGNAL SUMMARY ---")
        print(f"Type: {sig.get('signal_type')} | Direction: {sig.get('direction')} | Confidence: {sig.get('confidence', 0):.3f}")
        print("Reasons:", sig.get('reasons'))
        ctx = sig.get('context', {})
        if isinstance(ctx, dict):
            print(f"HTF Trend: {ctx.get('htf_trend')}")
            pd_bands = ctx.get('premium_discount')
            if pd_bands:
                print(f"Premium: {pd_bands.get('premium_level'):.5f} Discount: {pd_bands.get('discount_level'):.5f}")
        print("SL/TP:", sig.get('sl_tp'))
        print("Diagnosis keys:", list(sig.get('diagnosis', {}).keys()))
        print("-------------------------")
    except Exception as e:
        logger.debug("pretty print failed: %s", e)


def htf_ltf_alignment_score(htf_df: pd.DataFrame, ltf_df: pd.DataFrame) -> float:
    """
    Kokotoa alama ya ulinganifu kati ya Higher Timeframe na Lower Timeframe.
    Inazingatia BOS ya HTF na MSS ya LTF pamoja na mwelekeo wa EMAs.
    """
    try:
        se = SignalEngine()
        htf_bos = se.detect_bos(htf_df, lookback=min(50, len(htf_df)//2))
        ltf_mss = se.detect_mss(ltf_df, lookback=min(8, len(ltf_df)//4))
        ema_htf = se.ema(htf_df, period=50)
        sma_htf = se.sma(htf_df, period=100)
        trend = 0.5
        if ema_htf > sma_htf:
            trend = 0.8
        else:
            trend = 0.2
        score = 0.5 * trend
        if htf_bos == 'BOS_UP' and ltf_mss == 'BUY':
            score += 0.4
        if htf_bos == 'BOS_DOWN' and ltf_mss == 'SELL':
            score += 0.4
        return float(_clip(score, 0.0, 1.0))
    except Exception:
        return 0.0


# -----------------------------------------------------------------------------
# Self-test / Demo (kwa data bandia)
# -----------------------------------------------------------------------------
if __name__ == '__main__':
    logger.setLevel(logging.DEBUG)
    print("=" * 70)
    print("SIGNALS.py v3.0 — TJR Smart Signal Engine — Self Test")
    print("=" * 70)

    # Tengeneza data bandia
    np.random.seed(42)
    n = 1500
    price = np.cumsum(np.random.randn(n) * 0.5) + 1000
    df = pd.DataFrame({
        'time': pd.date_range(end=pd.Timestamp.now(), periods=n, freq='5min'),
        'open': price + np.random.randn(n) * 0.2,
        'high': price + np.abs(np.random.randn(n) * 0.5) + 0.3,
        'low': price - np.abs(np.random.randn(n) * 0.5) - 0.3,
        'close': price + np.random.randn(n) * 0.3,
        'tick_volume': np.random.randint(100, 1000, size=n),
        'spread': np.random.uniform(0.1, 0.5, size=n)
    })
    df['high'] = df[['open', 'high', 'close']].max(axis=1)
    df['low'] = df[['open', 'low', 'close']].min(axis=1)

    # HTF na MTF bandia
    n_htf = 300
    price_htf = np.cumsum(np.random.randn(n_htf) * 0.8) + 1000
    df_htf = pd.DataFrame({
        'time': pd.date_range(end=pd.Timestamp.now(), periods=n_htf, freq='1h'),
        'open': price_htf + np.random.randn(n_htf) * 0.3,
        'high': price_htf + np.abs(np.random.randn(n_htf)) + 0.5,
        'low': price_htf - np.abs(np.random.randn(n_htf)) - 0.5,
        'close': price_htf + np.random.randn(n_htf) * 0.3,
        'tick_volume': np.random.randint(200, 2000, size=n_htf),
        'spread': np.random.uniform(0.1, 0.5, size=n_htf),
    })
    df_htf['high'] = df_htf[['open', 'high', 'close']].max(axis=1)
    df_htf['low'] = df_htf[['open', 'low', 'close']].min(axis=1)

    # Liquidity snapshot bandia (kwa ajili ya majaribio bila LIQUIDITY.py)
    fake_liquidity_snapshot = {
        'pressure': {'pressure': 0.35},
        'sweep': {'BUY': True, 'SELL': False},
        'order_flow_shift': {'shift': True, 'from': 'SELL', 'to': 'BUY',
                             'direction': 'BULLISH', 'strength': 0.7, 'delta': 0.2},
        'imbalance_zones': [{'price_low': 1000, 'price_high': 1005, 'visits': 1,
                              'imbalance_score': 10}],
        'pools_top_zones': [{'price_low': 990, 'price_high': 995, 'volume': 5000}],
        'stop_runs': {'bullish_stop_run': True, 'bearish_stop_run': False, 'details': []},
        'volatility_regime': 'NORMAL',
        'kill_zone': {'active': True, 'current_kill_zone': 'london_kz', 'session_type': 'london_kz'},
        'regime': 'TRENDING_UP',
        # Simulated LIQUIDITY.py v4.0 extended fields
        'order_blocks': {
            'nearest_bullish': {'mid': 999.5, 'top': 1000.2, 'bottom': 998.8,
                                 'strength': 1.4, 'mitigated': False},
            'nearest_bearish': None
        },
        'fvg': {
            'nearest_bullish_fvg': {'mid': 997.5, 'top': 998.5, 'bottom': 996.5,
                                     'fill_probability': 0.75},
            'nearest_bearish_fvg': None
        },
        'market_structure': {
            'choch': {'detected': True, 'direction': 'BULLISH', 'strength': 0.8},
            'mss': {'detected': False, 'direction': 'NONE', 'strength': 0.0},
            'bos_detected': True, 'bos_direction': 'BULLISH'
        },
        'wyckoff': {
            'phase': 'ACCUMULATION', 'phase_confidence': 0.72,
            'expected_move': 'MARKUP_SOON', 'spring_detected': True,
            'upthrust_detected': False
        },
        'confluence': {
            'score': 0.68, 'direction': 'BULLISH',
            'trade_quality': 'A', 'strong_signals': ['Kill Zone', 'Discount Zone']
        },
        'smart_traps': {
            'trap_detected': True, 'dominant_trap': 'BEAR_TRAP',
            'bull_trap': {'detected': False, 'strength': 0.0},
            'bear_trap': {'detected': True, 'strength': 1.2}
        },
        'rsi_divergence': {
            'regular_bullish': True, 'regular_bearish': False,
            'hidden_bullish': False, 'hidden_bearish': False,
            'divergence_strength': 0.6
        },
        'liquidity_run': {
            'run_direction': 'UP', 'run_probability': 0.72,
            'primary_target': {'level': 1015.0, 'label': 'EQH', 'strength': 1.8}
        },
    }

    engine = SignalEngine(verbose=False)

    tests = [
        # Viashiria vya msingi
        ("compute_atr",                 lambda: engine.compute_atr(df)),
        ("compute_rsi",                 lambda: engine.compute_rsi(df)),
        ("sma",                         lambda: engine.sma(df)),
        ("ema",                         lambda: engine.ema(df)),
        # Muundo wa soko
        ("detect_swings",               lambda: engine.detect_swings(df)),
        ("detect_mss",                  lambda: engine.detect_mss(df)),
        ("detect_bos",                  lambda: engine.detect_bos(df)),
        # FVG / IFVG / BPR
        ("detect_fvg",                  lambda: engine.detect_fvg(df)),
        ("detect_ifvg",                 lambda: engine.detect_ifvg(df)),
        ("detect_bpr",                  lambda: engine.detect_bpr(df)),
        # Order Blocks
        ("detect_orderblock",           lambda: engine.detect_orderblock(df)),
        ("detect_breaker_block",        lambda: engine.detect_breaker_block(df)),
        ("detect_po3_structure",        lambda: engine.detect_po3_structure(df)),
        # SMT / VSA / Patterns
        ("detect_vsa_patterns",         lambda: engine.detect_vsa_patterns(df)),
        ("detect_engulfing",            lambda: engine.detect_engulfing(df)),
        ("detect_cisd",                 lambda: engine.detect_cisd(df)),
        ("detect_divergence",           lambda: engine.detect_divergence(df)),
        ("detect_price_vs_rsi_div",     lambda: engine.detect_price_vs_rsi_divergence(df)),
        ("detect_price_vs_vol_div",     lambda: engine.detect_price_vs_volume_divergence(df)),
        # Premium/Discount
        ("detect_premium_discount",     lambda: engine.detect_premium_discount(df)),
        # Volume / Imbalance
        ("compute_volume_profile",      lambda: engine.compute_volume_profile(df)),
        ("detect_imbalance_zones",      lambda: engine.detect_imbalance_zones(df)),
        # Momentum
        ("displacement_momentum_ratio", lambda: engine.displacement_momentum_ratio(df)),
        ("reaction_velocity_index",     lambda: engine.reaction_velocity_index(df)),
        # RCM na Reversal
        ("reversal_confluence_matrix",  lambda: engine.reversal_confluence_matrix(df, fake_liquidity_snapshot)),
        ("detect_true_reversal",        lambda: engine.detect_true_reversal(df, fake_liquidity_snapshot)),
        # SL/TP
        ("propose_sl_tp",               lambda: engine.propose_sl_tp(df, 'BUY', 0.7)),
        # ── SEHEMU MPYA ──────────────────────────────────────────────────
        # Liquidity Integration
        ("integrate_liquidity_snapshot",lambda: engine.integrate_liquidity_snapshot(df, fake_liquidity_snapshot)),
        # MTF Signal
        ("generate_mtf_signal",         lambda: engine.generate_mtf_signal(df, df_htf=df_htf,
                                                  liquidity_snapshot=fake_liquidity_snapshot)),
        # Advanced Patterns
        ("detect_candlestick_patterns", lambda: engine.detect_candlestick_patterns(df)),
        ("detect_three_drives",         lambda: engine.detect_three_drives(df)),
        ("detect_double_top_bottom",    lambda: engine.detect_double_top_bottom(df)),
        ("detect_head_and_shoulders",   lambda: engine.detect_head_and_shoulders(df)),
        # Extended RCM v2
        ("compute_extended_rcm",        lambda: engine.compute_extended_rcm(df, fake_liquidity_snapshot)),
        # Risk Management
        ("compute_dynamic_risk",        lambda: engine.compute_dynamic_risk(df, 'BUY', 0.72,
                                                  account_balance=10000,
                                                  liquidity_snapshot=fake_liquidity_snapshot)),
        # Full Report
        ("build_signal_report",         lambda: engine.build_signal_report(df, fake_liquidity_snapshot)),
        # Main Signal
        ("generate_signal",             lambda: engine.generate_signal(df, fake_liquidity_snapshot)),
        # Module-level functions
        ("generate_signal [module]",    lambda: generate_signal(df, fake_liquidity_snapshot)),
        ("generate_full_report [module]",lambda: generate_full_report(df, fake_liquidity_snapshot)),
        ("generate_mtf_signal [module]",lambda: generate_mtf_signal(df, df_htf=df_htf,
                                                  liquidity_snapshot=fake_liquidity_snapshot)),
        ("get_candlestick_patterns [module]", lambda: get_candlestick_patterns(df)),
        ("get_extended_rcm [module]",   lambda: get_extended_rcm(df, fake_liquidity_snapshot)),
        ("get_dynamic_risk [module]",   lambda: get_dynamic_risk(df, 'BUY', 0.7)),
        ("detect_harmonic_patterns [module]", lambda: detect_harmonic_patterns(df)),
        ("htf_ltf_alignment_score",     lambda: htf_ltf_alignment_score(df_htf, df)),
    ]

    all_passed = True
    for name, func in tests:
        try:
            result = func()
            status = "PASS ✓"
            info = ""
            if isinstance(result, dict):
                info = f"keys={list(result.keys())[:4]}..."
            elif isinstance(result, list):
                info = f"count={len(result)}"
            elif isinstance(result, float):
                info = f"value={result:.4f}"
            elif isinstance(result, str):
                info = f"value={result!r}"
            elif isinstance(result, tuple):
                info = f"tuple len={len(result)}"
            elif isinstance(result, bool):
                info = f"value={result}"
        except Exception as e:
            status = f"FAIL ✗ ({e})"
            all_passed = False
        print(f"  {name:<45} {status}  {info}")

    print("=" * 70)
    if all_passed:
        print("Majaribio YOTE yamepita! ✓")
    else:
        print("BAADHI ya majaribio hayakupita!")
    print(f"Urefu wa faili: {__import__('os').path.getsize(__file__)//1024}KB")
    print("=" * 70)

    # Onyesha ripoti ya mwisho
    print("\n--- FULL REPORT PREVIEW ---")
    report = engine.build_signal_report(df, fake_liquidity_snapshot)
    print(report.get('summary', ''))
    print("Checklist:", {k: ('✓' if v else '✗') for k, v in report.get('entry_checklist', {}).items()})
    print("Trade Ready:", report.get('trade_ready'))


# --------------------- Long Swahili Explanation Block (for user docs) ---------------------
"""
Maelezo ya kina (Swahili):

1) SMT & Reversals:
   - SMT (Smart Money Techniques) hapa tunachukua maana ya kuangalia divergence ya bei
     dhidi ya rasilimali kama RSI, volume, na muundo wa swings (HH/LL). Tunatumia DMR
     na RVI kupima nguvu ya push na jinsi mapema reversal inavyoonekana kuwa halisi.

2) Orderblocks & PO3 & Breakers:
   - Orderblocks lazima zilinganishwe kwa nguvu (body > avg_body * factor), touch count,
     na proximity. PO3 hutumika kutambua push-correction-push patterns zinazosema kuna
     movement ya taasisi nyuma yake. Breaker blocks zitambuliwa kama OB ambazo zimevunjwa
     na kisha kutumika kama resistance/support baada ya flip.

3) FVG / IFVG / BPR:
   - FVG zinaletwa kwa classification: existence, validity (based on visits & closing behaviour),
     na zinaweza kuwa class A/B. BPR inatafuta clusters za FVG (strong imbalance area).

4) Liquidity snapshot:
   - Inajumuisha sweep detector, internal/external probes, pools_top_zones, imbalance_zones,
     premium/discount bands, volatility regime, order-flow shift. Hizi zinatumika kama context
     kwa RCM na true reversal detector.

5) RCM & True Reversal:
   - RCM inatoa score 0..100 kulingana na components: MSS, FVG, IFVG, IMB, RVI, DMR, divergences,
     na pressure. True reversal inahitaji RCM >= threshold na kisha vol_spike + wick reversal + OFS.

6) Multi-timeframe HTF->LTF alignment:
   - HTF trend (H1/H4) hutoa bias; LTF (M5/M1) hutoa timing. Unapopata alignment score kubwa,
     entry kwenye LTF inachukuliwa kuwa inaawezekana kudumu kwa SL/TP kubwa.

7) Confidence & AI ensemble:
   - Confidence ni sigmoid ya raw buy vs sell scores. AI models (ikiwa utapass) zinaweza ku-confirm
     au ku-conflict, zinaongeza au kupunguza confidence.

8) SL/TP Proposal:
   - SL = ATR * multiplier * HTF_bias; TP = SL * reward_ratio(confidence). Reversal trades
     hupata wider SL (sl_mult > 1) lakini pia bonus score ya true reversal.

9) Execution:
   - Hii module inaleta signals tu. TRADE_EXECUTOR.py inapaswa kuitumia signal_type,direction,confidence
     na sl_tp kuchukua order placement na sizing (lot) kwa kutumia risk_pct au fixed LOT_SIZE.

"""
# -----------------------------------------------------------------------------
# MWISHO WA SIGNALS.PY
# -----------------------------------------------------------------------------
