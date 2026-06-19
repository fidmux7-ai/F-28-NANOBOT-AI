#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
LIQUIDITY_ENGINE.PY — NANOBOT AI INSTITUTIONAL LIQUIDITY ENGINE v10.0
================================================================================
Toleo   : 10.0.0
Mwandishi: NanoBot AI Core Team (imeboreshwa kutoka TJR Liquidity v4.0)

MAELEZO (Kiswahili):
    Injini kamili ya uchambuzi wa ukwasi (liquidity) kwa kiwango cha kitaasisi.
    Inatekeleza dhana zote za kisasa za SMT (Smart Money Techniques), ICT
    (Inner Circle Trader), na nadharia za kisasa za microstructure ya masoko.

VIPENGELE VIKUU (30+ uchambuzi wa kina):
    ✓ Volume Profile + POC (Point of Control) + Value Area High/Low
    ✓ VWAP + Standard Deviation Bands (±1SD, ±2SD, ±3SD)
    ✓ Cumulative Volume Delta (CVD) + Divergence Detection
    ✓ Liquidity Pools + Clusters (Supply/Demand zones)
    ✓ Order Flow Shift — Absorption, Exhaustion, Displacement
    ✓ Sweeps na Stop Runs (Internal + External)
    ✓ Imbalance Zones (wick-based)
    ✓ Equal Highs/Lows Detection
    ✓ Session Highs/Lows (Asia, London, New York)
    ✓ Kill Zone Activity Analysis
    ✓ Manipulation Detection (Iceberg + Spoofing)
    ✓ Premium/Discount Bands (Fibonacci-based)
    ✓ Liquidity Gradient (kiwango cha ukwasi kwa maeneo)
    ✓ Order Blocks (Bull + Bear) na Breaker Blocks
    ✓ Fair Value Gaps (FVG) — Bullish + Bearish
    ✓ Market Structure Shift (MSS/CHoCH/BOS)
    ✓ Composite Man Phase (Wyckoff/ICT)
    ✓ RSI Divergence (Regular + Hidden)
    ✓ Smart Money Traps Detection
    ✓ Liquidity Run Target Analysis
    ✓ Confluence Score — uchambuzi wa makubaliano ya ishara zote
    ✓ Full Snapshot kwa STRUCTURE_ENGINE.py
    ✓ Symbols 9: XAUUSDm, BTCUSDm, USTECm, US30m, SP500m,
                 EURUSDm, GBPUSDm, USDJPYm, VOLATILITY75

MATUMIZI:
    >>> from LIQUIDITY_ENGINE import LiquidityEngine
    >>> engine = LiquidityEngine(lookback=100)
    >>> snap   = engine.get_snapshot(df)
    >>> full   = engine.get_full_analysis(df)
    >>> score  = snap['liquidity_score']
================================================================================
"""
from __future__ import annotations

import math, logging, warnings, json, threading
from datetime import datetime, time as dtime
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

try:
    from scipy.signal import argrelextrema, find_peaks
    _SCIPY = True
except ImportError:
    _SCIPY = False
    warnings.warn("scipy haipatikani — swing detection itatumia loop fallback.", ImportWarning)

try:
    from symbol_info import SYMBOL_REGISTRY, normalize_symbol_name, EPS
    _SYMINFO = True
except ImportError:
    _SYMINFO = False
    EPS = 1e-10

# ── Logger ─────────────────────────────────────────────────────────────────────
logger = logging.getLogger("NanoBot_LIQUIDITY")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)-8s %(name)s: %(message)s"))
    logger.addHandler(_h)
logger.setLevel(logging.WARNING)

# ==============================================================================
# SECTION 1: CONSTANTS & DEFAULTS
# ==============================================================================

DEFAULT_LOOKBACK  = 80
ATR_PERIOD        = 14
VOLUME_BINS       = 80
IMBALANCE_GRID    = 50
MIN_DATA_BARS     = 30

# ==============================================================================
# SECTION 2: UTILITY FUNCTIONS
# ==============================================================================

def _ok(df: Optional[pd.DataFrame], n: int = MIN_DATA_BARS) -> bool:
    return df is not None and len(df) >= n

def _div(a: float, b: float, default: float = 0.0) -> float:
    return float(a / b) if abs(b) > EPS else default

def _clip(v: float, lo: float, hi: float) -> float:
    return float(max(lo, min(hi, v)))

def _sig(x: float, k: float = 6.0) -> float:
    try:    return 1.0 / (1.0 + math.exp(-k * x))
    except: return 0.0 if x < 0 else 1.0

def _lr_slope(y: np.ndarray) -> float:
    """Linear regression slope"""
    n = len(y)
    if n < 2:
        return 0.0
    x = np.arange(n, dtype=float)
    d = n * np.sum(x*x) - np.sum(x)**2
    return float((n * np.sum(x*y) - np.sum(x)*np.sum(y)) / d) if abs(d) > EPS else 0.0

def _rolling_zscore(s: pd.Series, w: int) -> pd.Series:
    mu = s.rolling(w).mean(); sd = s.rolling(w).std()
    return (s - mu) / (sd + EPS)

def _percentile_rank(s: pd.Series, val: float) -> float:
    v = s.dropna().values
    return float(np.sum(v <= val) / len(v) * 100) if len(v) else 50.0

def normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    """Rekebisha majina ya kolamu kuwa lowercase standard"""
    if df is None or df.empty:
        return pd.DataFrame()
    df = df.copy()
    exp = ['time','open','high','low','close','tick_volume','volume','spread']
    rename = {c: c.lower() for c in df.columns if c.lower() in exp and c != c.lower()}
    df = df.rename(columns=rename)
    if 'volume' in df.columns and 'tick_volume' not in df.columns:
        df = df.rename(columns={'volume': 'tick_volume'})
    if 'tick_volume' not in df.columns:
        df['tick_volume'] = 0.0
    for col in ['open','high','low','close']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    if 'time' in df.columns:
        try: df['time'] = pd.to_datetime(df['time'])
        except Exception: pass
    return df

def _atr_series(df: pd.DataFrame, p: int = ATR_PERIOD) -> pd.Series:
    if not _ok(df, p + 2):
        return pd.Series(dtype=float)
    h = df['high']; l = df['low']; c = df['close'].shift(1)
    tr = pd.concat([h-l, (h-c).abs(), (l-c).abs()], axis=1).max(axis=1)
    return tr.rolling(p, min_periods=1).mean()

def _atr(df: pd.DataFrame, p: int = ATR_PERIOD) -> float:
    s = _atr_series(df, p)
    return float(s.iloc[-1]) if not s.empty else float((df['high'] - df['low']).mean())

def _find_swings(df: pd.DataFrame, left: int = 3, right: int = 3) -> Tuple[List[int], List[int]]:
    """Gundua swing highs na lows"""
    if not _ok(df, left + right + 2):
        return [], []
    h = df['high'].values.astype(float)
    l = df['low'].values.astype(float)
    n = len(df)
    if _SCIPY:
        order = max(left, right)
        sh = [i for i in argrelextrema(h, np.greater_equal, order=order)[0] if left <= i < n - right]
        sl = [i for i in argrelextrema(l, np.less_equal,    order=order)[0] if left <= i < n - right]
    else:
        sh, sl = [], []
        for i in range(left, n - right):
            if all(h[i] >= h[j] for j in range(i-left, i+right+1) if j != i): sh.append(i)
            if all(l[i] <= l[j] for j in range(i-left, i+right+1) if j != i): sl.append(i)
    return sh, sl


# ==============================================================================
# SECTION 3: CORE INDICATORS ENGINE
# ==============================================================================

class CoreIndicators:
    """Viashiria vya msingi vya LIQUIDITY_ENGINE"""

    def __init__(self, atr_period: int = ATR_PERIOD):
        self.atr_period = atr_period

    def atr(self, df: pd.DataFrame) -> float:
        return _atr(df, self.atr_period)

    def atr_series(self, df: pd.DataFrame) -> pd.Series:
        return _atr_series(df, self.atr_period)

    def rsi(self, df: pd.DataFrame, period: int = 14) -> float:
        """RSI — Relative Strength Index"""
        if not _ok(df, period + 2):
            return 50.0
        try:
            d = df['close'].diff()
            g = d.clip(lower=0).rolling(period, min_periods=1).mean()
            l = (-d).clip(lower=0).rolling(period, min_periods=1).mean()
            gl = float(g.iloc[-1]); ll = float(l.iloc[-1])
            if ll < EPS: return 100.0 if gl > 0 else 50.0
            return float(100.0 - 100.0 / (1.0 + gl / ll))
        except Exception: return 50.0

    def vwap(self, df: pd.DataFrame, session_reset: bool = True) -> Dict[str, Any]:
        """VWAP + Standard Deviation Bands ±1SD, ±2SD, ±3SD"""
        res = {k: None for k in ['vwap','upper_1sd','upper_2sd','upper_3sd',
                                   'lower_1sd','lower_2sd','lower_3sd','std']}
        res['price_relative_to_vwap'] = 'ABOVE'
        if not _ok(df, 10) or 'tick_volume' not in df.columns:
            return res
        try:
            d = df.copy()
            d['typical'] = (d['high'] + d['low'] + d['close']) / 3.0
            if session_reset and 'time' in d.columns:
                try:
                    d['_date'] = pd.to_datetime(d['time']).dt.date
                    last_date  = d['_date'].iloc[-1]
                    d = d[d['_date'] == last_date]
                    if len(d) < 5: d = df.copy(); d['typical'] = (d['high']+d['low']+d['close'])/3
                except Exception: pass
            vol = d['tick_volume'].values.astype(float)
            tp  = d['typical'].values.astype(float)
            cum_vp = np.cumsum(tp * vol); cum_v = np.cumsum(vol)
            vwap_s = cum_vp / (cum_v + EPS)
            vwap_v = float(vwap_s[-1])
            var_s  = np.cumsum(vol * (tp - vwap_s)**2) / (cum_v + EPS)
            std    = float(np.sqrt(var_s[-1]))
            cp     = float(df['close'].iloc[-1])
            res.update({
                'vwap': vwap_v,
                'upper_1sd': vwap_v + std,    'lower_1sd': vwap_v - std,
                'upper_2sd': vwap_v + 2*std,  'lower_2sd': vwap_v - 2*std,
                'upper_3sd': vwap_v + 3*std,  'lower_3sd': vwap_v - 3*std,
                'std': std,
                'price_relative_to_vwap': 'ABOVE' if cp > vwap_v else 'BELOW',
            })
        except Exception as e:
            logger.debug("VWAP: %s", e)
        return res

    def cvd(self, df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """Cumulative Volume Delta — buy vol minus sell vol"""
        res = {'cvd_current': 0.0, 'cvd_trend': 'FLAT', 'divergence': False, 'series': []}
        if not _ok(df, 20) or 'tick_volume' not in df.columns:
            return res
        try:
            w = df.iloc[-lookback:].copy()
            pc = w['close'] - w['open']
            w['delta'] = np.where(pc > 0, w['tick_volume'],
                          np.where(pc < 0, -w['tick_volume'], 0.0))
            cvd_s = w['delta'].cumsum()
            cur   = float(cvd_s.iloc[-1])
            slope = _lr_slope(cvd_s.values[-5:]) if len(cvd_s) >= 5 else 0
            trend = 'RISING' if slope > 0.1 else 'FALLING' if slope < -0.1 else 'FLAT'
            pt    = float(w['close'].iloc[-1] - w['close'].iloc[-5]) if len(w) >= 5 else 0
            div   = (cur > 0 and pt < 0) or (cur < 0 and pt > 0)
            res.update({'cvd_current': cur, 'cvd_trend': trend,
                        'divergence': div, 'series': cvd_s.values.tolist()[-20:]})
        except Exception as e:
            logger.debug("CVD: %s", e)
        return res

    def volume_profile(self, df: pd.DataFrame, bins: int = VOLUME_BINS,
                        lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """Volume Profile + POC + Value Area High/Low + HVN/LVN"""
        empty = {'poc': None, 'value_area_low': None, 'value_area_high': None,
                 'top_zones': [], 'hvn': [], 'lvn': [], 'poc_strength': 0.0,
                 'edges': [], 'volumes': []}
        if not _ok(df, lookback + 2):
            return empty
        try:
            w   = df.iloc[-(lookback+1):-1].copy()
            hi  = float(w['high'].max()); lo = float(w['low'].min())
            if hi <= lo: return empty
            pr  = w['close'].values.astype(float)
            vl  = w['tick_volume'].values.astype(float) if 'tick_volume' in w.columns else np.ones(len(w))
            hist, edges = np.histogram(pr, bins=bins, range=(lo, hi), weights=vl)
            tot = hist.sum()
            if tot <= 0: return empty
            poc_i = int(np.argmax(hist))
            poc_p = float((edges[poc_i] + edges[poc_i+1]) / 2)
            # Value Area 70%
            target = tot * 0.70; cum = 0.0; va = [poc_i]
            left, right = poc_i-1, poc_i+1
            while cum < target:
                cum = sum(hist[i] for i in va)
                if cum >= target: break
                cl = hist[left] if left >= 0 else 0
                cr = hist[right] if right < bins else 0
                if cl >= cr and left >= 0:   va.append(left); left -= 1
                elif cr > 0 and right < bins: va.append(right); right += 1
                else: break
            va_s = sorted(va)
            va_lo = float(edges[va_s[0]]); va_hi = float(edges[va_s[-1]+1])
            # HVN & LVN
            mean_v = hist.mean(); std_v = hist.std()
            hvn = [{'price_low': float(edges[i]), 'price_high': float(edges[i+1]),
                    'volume': float(hist[i])}
                   for i in range(len(hist)) if hist[i] > mean_v + std_v]
            lvn = [{'price_low': float(edges[i]), 'price_high': float(edges[i+1]),
                    'volume': float(hist[i])}
                   for i in range(len(hist)) if hist[i] < mean_v * 0.5]
            top6 = np.argsort(hist)[-6:][::-1]
            top_zones = [{'price_low': float(edges[i]), 'price_high': float(edges[i+1]),
                          'volume': float(hist[i])} for i in top6]
            return {
                'poc': poc_p, 'value_area_low': va_lo, 'value_area_high': va_hi,
                'poc_strength': float(hist[poc_i] / tot),
                'top_zones': top_zones, 'hvn': hvn, 'lvn': lvn,
                'edges': edges.tolist(), 'volumes': hist.tolist(),
            }
        except Exception as e:
            logger.debug("VolumeProfile: %s", e)
            return empty

# ==============================================================================
# SECTION 4: LIQUIDITY PRESSURE & FLOW ENGINE
# ==============================================================================

class FlowEngine:
    """Order Flow Shift, Absorption, Exhaustion, Displacement"""

    def liquidity_pressure(self, df: pd.DataFrame,
                            lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """Buy/Sell dominance — pressure (-1 sell) hadi (+1 buy)"""
        default = {'pressure': 0.0, 'buy_volume': 0.0, 'sell_volume': 0.0,
                   'dominant_side': 'NEUTRAL', 'buy_pct': 50.0, 'sell_pct': 50.0}
        if not _ok(df, lookback + 2) or 'tick_volume' not in df.columns:
            return default
        try:
            w  = df.iloc[-(lookback+1):-1].copy()
            pc = w['close'] - w['open']
            bv = float(np.where(pc > 0, w['tick_volume'], 0).sum())
            sv = float(np.where(pc < 0, w['tick_volume'], 0).sum())
            tot = bv + sv
            if tot < EPS: return default
            p   = (bv - sv) / tot
            dom = 'BUY' if p > 0.25 else 'SELL' if p < -0.25 else 'NEUTRAL'
            return {'pressure': float(p), 'buy_volume': bv, 'sell_volume': sv,
                    'dominant_side': dom,
                    'buy_pct': round(bv/tot*100, 1), 'sell_pct': round(sv/tot*100, 1)}
        except Exception as e:
            logger.debug("LiqPressure: %s", e)
            return default

    def order_flow_shift(self, df: pd.DataFrame,
                          lookback: int = 20) -> Dict[str, Any]:
        """Mabadiliko ya order flow — Absorption, Exhaustion, Displacement"""
        default = {'direction': 'NONE', 'strength': 0.0, 'valid': False,
                   'shift': False, 'from': 'NONE', 'to': 'NONE',
                   'absorption': False, 'exhaustion': False, 'displacement': False,
                   'displacement_strength': 0.0, 'volume_trend': 'stable',
                   'curr_delta': 0.0, 'prev_delta': 0.0}
        if not _ok(df, lookback*2 + 5) or 'tick_volume' not in df.columns:
            return default
        try:
            w  = df.iloc[-(lookback*2):].copy()
            pc = w['close'].diff()
            w['bv'] = np.where(pc > 0, w['tick_volume'], 0.0)
            w['sv'] = np.where(pc < 0, w['tick_volume'], 0.0)
            cur = w.iloc[-lookback:]; prv = w.iloc[-2*lookback:-lookback]
            cd = float(cur['bv'].sum()) - float(cur['sv'].sum())
            pd_ = float(prv['bv'].sum()) - float(prv['sv'].sum())
            dc = cd - pd_
            # Displacement strength
            atr_v   = _atr(df)
            pc_move = abs(float(cur['close'].iloc[-1]) - float(cur['close'].iloc[0]))
            disp    = float(_div(pc_move, atr_v))
            # Absorption: volume↑ but range↓
            va = float(cur['tick_volume'].mean()); vb = float(prv['tick_volume'].mean())
            ra = float(cur['high'].max() - cur['low'].min())
            rb = max(float(prv['high'].max() - prv['low'].min()), EPS)
            absorption   = va > vb * 1.45 and ra < rb * 0.80
            exhaustion   = va < vb * 0.72 and abs(cd) > abs(pd_) * 0.50
            disp_flag    = disp > 1.0
            # Direction
            direction = 'NONE'; fr = 'NONE'; to = 'NONE'
            if pd_ < 0 and cd > 0: direction = 'BULLISH'; fr = 'SELL'; to = 'BUY'
            elif pd_ > 0 and cd < 0: direction = 'BEARISH'; fr = 'BUY'; to = 'SELL'
            # Volume trend
            vsl = _lr_slope(w['tick_volume'].values[-5:].astype(float))
            vtrd = 'rising' if vsl > 0.5 else 'falling' if vsl < -0.5 else 'stable'
            # Strength
            tot_cv = float(cur['tick_volume'].sum()) + EPS
            strength = abs(cd) / tot_cv
            if absorption: strength += 0.3
            if disp > 0.5:  strength += disp * 0.3
            if exhaustion:  strength += 0.2
            strength = min(float(strength), 2.0)
            return {
                'direction': direction, 'strength': round(strength, 3),
                'valid': direction != 'NONE', 'shift': direction != 'NONE',
                'from': fr, 'to': to, 'absorption': bool(absorption),
                'exhaustion': bool(exhaustion), 'displacement': bool(disp_flag),
                'displacement_strength': round(disp, 3),
                'volume_trend': vtrd, 'curr_delta': float(cd), 'prev_delta': float(pd_),
            }
        except Exception as e:
            logger.debug("OFS: %s", e)
            return default

    def absorption(self, df: pd.DataFrame, window: int = 10) -> Dict[str, Any]:
        """Detect absorption — volume kubwa, mwendo mdogo wa bei"""
        res = {'absorption_detected': False, 'side': 'NONE',
               'strength': 0.0, 'bars': 0}
        if not _ok(df, window + 5) or 'tick_volume' not in df.columns:
            return res
        try:
            sub    = df.iloc[-window:]
            avg_v  = float(sub['tick_volume'].mean())
            atr_v  = _atr(df)
            high_v = sub[sub['tick_volume'] > avg_v * 1.5]
            if len(high_v) < 2: return res
            rng = float(high_v['high'].max() - high_v['low'].min())
            if rng < atr_v * 0.5:
                side = 'BUY' if float((high_v['close'] - high_v['open']).sum()) > 0 else 'SELL'
                res.update({'absorption_detected': True, 'side': side,
                             'strength': float(_div(len(high_v), window)),
                             'bars': len(high_v)})
        except Exception as e:
            logger.debug("Absorption: %s", e)
        return res

# ==============================================================================
# SECTION 5: SWEEP & STOP ENGINE
# ==============================================================================

class SweepEngine:
    """Sweeps, Stop Runs, Internal/External Probes"""

    def detect_sweeps(self, df: pd.DataFrame,
                       lookback: int = DEFAULT_LOOKBACK,
                       wick_thresh: float = 0.45) -> Dict[str, Any]:
        """
        Tambua liquidity sweeps — bei inavunja swing high/low kwa wick ndefu
        kisha inarudi ndani. Hii ni ishara ya shughuli za taasisi.
        """
        res = {'BUY': False, 'SELL': False, 'bear_sweep': False, 'bull_sweep': False,
               'details': [], 'sweep_count': 0, 'sweep_strength': 0.0}
        if not _ok(df, lookback + 5): return res
        try:
            w   = df.iloc[-(lookback+1):-1].copy().reset_index(drop=True)
            sh, sl = _find_swings(w, 3, 3)
            atr_v = _atr(df)
            last  = df.iloc[-1]
            max_strength = 0.0

            for idx in sh:
                swing_h = float(w.iloc[idx]['high'])
                if float(last['high']) > swing_h:
                    wick_up = float(last['high'] - max(last['close'], last['open']))
                    if wick_up > wick_thresh * atr_v:
                        str_v = _div(wick_up, atr_v)
                        max_strength = max(max_strength, str_v)
                        res['SELL'] = True; res['bear_sweep'] = True
                        res['details'].append({
                            'type': 'SELL_SWEEP', 'swept_level': swing_h,
                            'wick': wick_up, 'atr_ratio': round(str_v, 3)})

            for idx in sl:
                swing_l = float(w.iloc[idx]['low'])
                if float(last['low']) < swing_l:
                    wick_dn = float(min(last['close'], last['open']) - last['low'])
                    if wick_dn > wick_thresh * atr_v:
                        str_v = _div(wick_dn, atr_v)
                        max_strength = max(max_strength, str_v)
                        res['BUY'] = True; res['bull_sweep'] = True
                        res['details'].append({
                            'type': 'BUY_SWEEP', 'swept_level': swing_l,
                            'wick': wick_dn, 'atr_ratio': round(str_v, 3)})

            res['sweep_count']    = len(res['details'])
            res['sweep_strength'] = round(max_strength, 3)
        except Exception as e:
            logger.debug("Sweeps: %s", e)
        return res

    def stop_runs(self, df: pd.DataFrame, lookback: int = 20,
                   vol_mult: float = 1.5) -> Dict[str, Any]:
        """Kuwinda Stop Loss — mwendo wa ghafla kisha kurudi haraka"""
        res = {'bullish_stop_run': False, 'bearish_stop_run': False, 'details': []}
        if not _ok(df, lookback + 5) or 'tick_volume' not in df.columns:
            return res
        try:
            avg_v = float(df.iloc[-lookback-1:-1]['tick_volume'].mean())
            last  = df.iloc[-1]; prev = df.iloc[-2]
            atr_v = _atr(df)
            wd    = float(min(last['close'], last['open']) - last['low'])
            wu    = float(last['high'] - max(last['close'], last['open']))
            # Bullish stop run: sweep chini kisha kurudi juu
            if (float(last['low']) < float(prev['low']) * 0.998 and
                    float(last['close']) > float(last['open']) and
                    wd > 0.28 * atr_v and
                    float(last['tick_volume']) > avg_v * vol_mult):
                res['bullish_stop_run'] = True
                res['details'].append({'type': 'BULL', 'level': float(last['low']),
                    'wick': wd, 'vol_ratio': round(_div(float(last['tick_volume']), avg_v), 2)})
            # Bearish stop run: sweep juu kisha kushuka
            if (float(last['high']) > float(prev['high']) * 1.002 and
                    float(last['close']) < float(last['open']) and
                    wu > 0.28 * atr_v and
                    float(last['tick_volume']) > avg_v * vol_mult):
                res['bearish_stop_run'] = True
                res['details'].append({'type': 'BEAR', 'level': float(last['high']),
                    'wick': wu, 'vol_ratio': round(_div(float(last['tick_volume']), avg_v), 2)})
        except Exception as e:
            logger.debug("StopRuns: %s", e)
        return res

    def sweep_confirmation(self, df: pd.DataFrame, lookback: int = 50) -> Dict[str, Any]:
        """Thibitisha sweep kwa displacement iliyofuata"""
        res = {'confirmed': False, 'direction': 'NONE', 'displacement': 0.0}
        if not _ok(df, lookback + 5): return res
        try:
            sw = self.detect_sweeps(df, lookback)
            if not sw['BUY'] and not sw['SELL']: return res
            atr_v = _atr(df)
            mv    = abs(float(df['close'].iloc[-1]) - float(df.iloc[-4]['close']))
            disp  = _div(mv, atr_v)
            if disp > 0.5:
                res.update({'confirmed': True,
                             'direction': 'UP' if sw['BUY'] else 'DOWN',
                             'displacement': round(disp, 3)})
        except Exception as e:
            logger.debug("SweepConf: %s", e)
        return res

    def equal_highs_lows(self, df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK,
                          tolerance: float = 0.003) -> Dict[str, Any]:
        """Gundua Equal Highs/Lows — maeneo ya liquidity clusters"""
        res = {'equal_highs': [], 'equal_lows': []}
        if not _ok(df, lookback + 5): return res
        try:
            w   = df.iloc[-lookback:].copy().reset_index(drop=True)
            sh, sl = _find_swings(w, 3, 3)
            atr_v = _atr(df); tol = atr_v * 2
            # Equal Highs
            highs = [(i, float(w.iloc[i]['high'])) for i in sh]
            for i in range(len(highs)):
                for j in range(i+1, len(highs)):
                    if abs(highs[i][1] - highs[j][1]) < tol:
                        res['equal_highs'].append({
                            'level': round((highs[i][1] + highs[j][1]) / 2, 6),
                            'idx1': highs[i][0], 'idx2': highs[j][0],
                            'strength': round(1 - abs(highs[i][1]-highs[j][1])/(tol+EPS), 3)})
            # Equal Lows
            lows = [(i, float(w.iloc[i]['low'])) for i in sl]
            for i in range(len(lows)):
                for j in range(i+1, len(lows)):
                    if abs(lows[i][1] - lows[j][1]) < tol:
                        res['equal_lows'].append({
                            'level': round((lows[i][1] + lows[j][1]) / 2, 6),
                            'idx1': lows[i][0], 'idx2': lows[j][0],
                            'strength': round(1 - abs(lows[i][1]-lows[j][1])/(tol+EPS), 3)})
        except Exception as e:
            logger.debug("EqualHL: %s", e)
        return res

    def internal_external_probes(self, df: pd.DataFrame,
                                   lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """Bei inachunguza ukwasi wa ndani (internal) au nje (external)?"""
        res = {'internal': False, 'external': False, 'probe_direction': 'NONE',
               'details': {}, 'internal_zone': None, 'external_level': None}
        if not _ok(df, lookback + 5): return res
        try:
            w   = df.iloc[-(lookback+1):-1]
            rh  = float(w['high'].max()); rl = float(w['low'].min())
            rm  = (rh + rl) / 2
            rec = df.iloc[-5:]
            atr_v = _atr(df); tol = atr_v * 0.10
            if float(rec['high'].max()) >= rh - tol:
                res.update({'external': True, 'probe_direction': 'UP',
                             'external_level': rh, 'details': {'type': 'BEARISH_EXTERNAL'}})
            if float(rec['low'].min()) <= rl + tol:
                res.update({'external': True, 'probe_direction': 'DOWN',
                             'external_level': rl, 'details': {'type': 'BULLISH_EXTERNAL'}})
            if not res['external']:
                cp = float(df['close'].iloc[-1])
                if abs(cp - rm) < atr_v:
                    res.update({'internal': True, 'internal_zone': rm,
                                 'probe_direction': 'UP' if cp > rm else 'DOWN'})
            res['details'].update({'range_high': rh, 'range_low': rl, 'range_mid': rm})
        except Exception as e:
            logger.debug("InternalExternal: %s", e)
        return res


# ==============================================================================
# SECTION 6: ZONE DETECTION ENGINE
# ==============================================================================

class ZoneEngine:
    """Imbalance Zones, Liquidity Clusters, Premium/Discount, Fibonacci"""

    def imbalance_zones(self, df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK,
                         grid_bins: int = IMBALANCE_GRID) -> List[Dict[str, Any]]:
        """Maeneo ya kutokuwa na usawa — wick ndefu kuliko mwili = imbalance"""
        if not _ok(df, lookback + 2): return []
        try:
            w  = df.iloc[-(lookback+1):-1].copy()
            hi = float(w['high'].max()); lo = float(w['low'].min())
            if hi <= lo: return []
            bins = np.linspace(lo, hi, grid_bins + 1)
            w = w.copy()
            w['body']  = (w['close'] - w['open']).abs()
            w['range'] = w['high'] - w['low']
            w['wick']  = w['range'] - w['body']
            w['imb']   = (w['wick'] - w['body']).clip(lower=0)
            w['mid']   = (w['high'] + w['low']) / 2
            w['bin']   = np.digitize(w['mid'].values, bins) - 1
            w['bin']   = w['bin'].clip(0, grid_bins - 1)
            grp = w.groupby('bin').agg(
                visits=('range', 'count'),
                imb_score=('imb', 'sum'),
                avg_body=('body', 'mean'),
                avg_wick=('wick', 'mean'),
            ).reset_index()
            zones = []
            for _, r in grp.iterrows():
                if int(r['visits']) <= 2 and r['imb_score'] > 0:
                    bi = int(r['bin'])
                    if bi >= len(bins) - 1: continue
                    zones.append({
                        'price_low':  float(bins[bi]),
                        'price_high': float(bins[bi+1]),
                        'visits':     int(r['visits']),
                        'imb_score':  float(r['imb_score']),
                        'wick_body_ratio': float(_div(r['avg_wick'], r['avg_body'] + EPS)),
                    })
            zones.sort(key=lambda z: z['imb_score'], reverse=True)
            return zones
        except Exception as e:
            logger.debug("ImbalanceZones: %s", e)
            return []

    def liquidity_clusters(self, df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK,
                            bins: int = 50, min_cluster_pct: float = 0.08) -> List[Dict[str, Any]]:
        """Makundi ya ukwasi — maeneo ya amri za taasisi"""
        if not _ok(df, lookback + 2) or 'tick_volume' not in df.columns: return []
        try:
            w   = df.iloc[-(lookback+1):-1].copy()
            hi  = float(w['high'].max()); lo = float(w['low'].min())
            if hi <= lo: return []
            pr  = w['close'].values.astype(float)
            vl  = w['tick_volume'].values.astype(float)
            hist, edges = np.histogram(pr, bins=bins, range=(lo, hi), weights=vl)
            tot = hist.sum()
            if tot <= 0: return []
            cur_p = float(df['close'].iloc[-1])
            clusters = []
            for i in range(len(hist)):
                frac = hist[i] / tot
                if frac >= min_cluster_pct:
                    pl = float(edges[i]); ph = float(edges[i+1])
                    mid = (pl + ph) / 2
                    typ = 'SUPPORT' if mid < cur_p else 'RESISTANCE'
                    clusters.append({
                        'type': typ, 'price_low': pl, 'price_high': ph,
                        'volume': float(hist[i]), 'pct_of_total': round(float(frac)*100, 2),
                        'distance': round(abs(cur_p - mid), 6),
                    })
            clusters.sort(key=lambda c: c['pct_of_total'], reverse=True)
            return clusters
        except Exception as e:
            logger.debug("LiqClusters: %s", e)
            return []

    def premium_discount(self, df: pd.DataFrame,
                          lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """Premium/Discount/Equilibrium kulingana na range na Fibonacci"""
        res = {'zone': 'EQUILIBRIUM', 'equilibrium': None, 'premium_hi': None,
               'premium_lo': None, 'discount_hi': None, 'discount_lo': None,
               'current_pct': 0.5, 'premium_discount_score': 0.0}
        if not _ok(df, lookback): return res
        try:
            w  = df.iloc[-lookback:]
            hi = float(w['high'].max()); lo = float(w['low'].min())
            if hi <= lo: return res
            eq = (hi + lo) / 2; rng = hi - lo
            pr_hi = hi - rng * 0.25; pr_lo = eq
            di_hi = eq;             di_lo = lo + rng * 0.25
            cp  = float(df['close'].iloc[-1])
            pct = _clip((cp - lo) / (rng + EPS), 0, 1)
            if cp >= pr_hi:   zone = 'PREMIUM_EXTREME'
            elif cp >= pr_lo: zone = 'PREMIUM'
            elif cp <= di_lo: zone = 'DISCOUNT_EXTREME'
            elif cp <= di_hi: zone = 'DISCOUNT'
            else:             zone = 'EQUILIBRIUM'
            score = abs(pct - 0.5) * 2
            res.update({'zone': zone, 'equilibrium': eq,
                         'premium_hi': pr_hi, 'premium_lo': pr_lo,
                         'discount_hi': di_hi, 'discount_lo': di_lo,
                         'current_pct': round(pct, 3),
                         'premium_discount_score': round(score, 3)})
        except Exception as e:
            logger.debug("PremDisc: %s", e)
        return res

    def fibonacci_levels(self, df: pd.DataFrame,
                          lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """Viwango vya Fibonacci — retracement na extension"""
        res = {'levels': {}, 'extensions': {}, 'nearest_level': None,
               'nearest_distance_atr': 999.0}
        if not _ok(df, lookback): return res
        try:
            w  = df.iloc[-lookback:]
            hi = float(w['high'].max()); lo = float(w['low'].min())
            rng = hi - lo
            if rng < EPS: return res
            fibs    = [0.0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0]
            ext_lvl = [1.272, 1.414, 1.618, 2.0, 2.618]
            trend   = 'UP' if float(df['close'].iloc[-1]) > float(df['close'].iloc[-lookback//2]) else 'DOWN'
            levels  = {}; exts = {}
            if trend == 'UP':
                for f in fibs:  levels[f"{f:.3f}"] = round(hi - rng * f, 8)
                for f in ext_lvl: exts[f"{f:.3f}"] = round(lo  + rng * f, 8)
            else:
                for f in fibs:  levels[f"{f:.3f}"] = round(lo + rng * f, 8)
                for f in ext_lvl: exts[f"{f:.3f}"] = round(hi - rng * f, 8)
            cp    = float(df['close'].iloc[-1])
            atr_v = _atr(df)
            nearest = min(levels.items(), key=lambda x: abs(x[1] - cp), default=(None, None))
            if nearest[1] is not None:
                res['nearest_level']        = nearest[0]
                res['nearest_distance_atr'] = round(_div(abs(nearest[1] - cp), atr_v), 3)
            res.update({'levels': levels, 'extensions': exts})
        except Exception as e:
            logger.debug("Fibonacci: %s", e)
        return res

    def swing_levels(self, df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK,
                      n_levels: int = 5) -> Dict[str, Any]:
        """Viwango vikuu vya swing — support na resistance"""
        res = {'resistance': [], 'support': [], 'current_support': None,
               'current_resistance': None}
        if not _ok(df, lookback + 5): return res
        try:
            w   = df.iloc[-lookback:].copy().reset_index(drop=True)
            sh, sl = _find_swings(w, 3, 3)
            cp = float(df['close'].iloc[-1])
            # Resistance = swing highs juu ya bei ya sasa
            res_ls = sorted(
                [{'level': float(w.iloc[i]['high']), 'idx': i} for i in sh
                 if float(w.iloc[i]['high']) > cp],
                key=lambda x: x['level'])[:n_levels]
            # Support = swing lows chini ya bei ya sasa
            sup_ls = sorted(
                [{'level': float(w.iloc[i]['low']), 'idx': i} for i in sl
                 if float(w.iloc[i]['low']) < cp],
                key=lambda x: x['level'], reverse=True)[:n_levels]
            res.update({
                'resistance': res_ls, 'support': sup_ls,
                'current_resistance': res_ls[0]['level'] if res_ls else None,
                'current_support':    sup_ls[0]['level'] if sup_ls else None,
            })
        except Exception as e:
            logger.debug("SwingLevels: %s", e)
        return res

    def liquidity_gradient(self, df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK,
                            grid_size: int = 20) -> Dict[str, Any]:
        """Gradient ya ukwasi — inaonyesha nguvu ya ukwasi kwa maeneo"""
        res = {'gradient': [], 'highest_liquidity': None, 'lowest_liquidity': None}
        if not _ok(df, lookback + 2): return res
        try:
            w  = df.iloc[-lookback:].copy()
            hi = float(w['high'].max()); lo = float(w['low'].min())
            if hi <= lo: return res
            bins = np.linspace(lo, hi, grid_size + 1)
            w['range'] = w['high'] - w['low']
            w['visits'] = 1
            w['bin'] = np.digitize(w[['high','low']].mean(axis=1).values, bins) - 1
            w['bin'] = w['bin'].clip(0, grid_size - 1)
            grp = w.groupby('bin').agg(
                visits=('visits','sum'), avg_range=('range','mean')
            ).reindex(range(grid_size), fill_value=0).reset_index(drop=True)
            gradient = []
            for i, row in grp.iterrows():
                score = float(row['visits']) * float(row['avg_range'] or 0)
                gradient.append({'price_low': float(bins[i]),
                                   'price_high': float(bins[i+1]),
                                   'score': round(score, 4)})
            if gradient:
                gradient.sort(key=lambda g: g['score'], reverse=True)
                res['highest_liquidity'] = gradient[0]['price_low']
                res['lowest_liquidity']  = gradient[-1]['price_low']
            res['gradient'] = gradient
        except Exception as e:
            logger.debug("LiqGrad: %s", e)
        return res

# ==============================================================================
# SECTION 7: SESSION & MANIPULATION ENGINE
# ==============================================================================

class SessionEngine:
    """Session Highs/Lows, Kill Zones, Manipulation, Iceberg, Spoofing"""

    SESSION_HOURS: Dict[str, Tuple[int, int]] = {
        'ASIA':     (0,  9),
        'LONDON':   (7,  16),
        'NEW_YORK': (13, 22),
    }

    KILL_ZONES: Dict[str, Tuple[int, int]] = {
        'LONDON_OPEN':   (7,  9),
        'NY_OPEN':       (13, 15),
        'NY_LONDON_OVL': (13, 16),
        'LONDON_CLOSE':  (15, 17),
        'ASIA_OPEN':     (0,  2),
    }

    def session_highs_lows(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Highs na Lows za kila session ya leo"""
        res = {s: {'high': None, 'low': None} for s in self.SESSION_HOURS}
        res['current_session'] = 'OFF_PEAK'
        if not _ok(df, 5) or 'time' not in df.columns: return res
        try:
            d = df.copy()
            d['time'] = pd.to_datetime(d['time'])
            d['hour'] = d['time'].dt.hour
            d['date'] = d['time'].dt.date
            today = d['date'].iloc[-1]
            tod   = d[d['date'] == today]
            h     = datetime.utcnow().hour
            for name, (start, end) in self.SESSION_HOURS.items():
                s = tod[tod['hour'].between(start, end-1)]
                if not s.empty:
                    res[name] = {'high': float(s['high'].max()),
                                  'low': float(s['low'].min())}
                if start <= h < end:
                    res['current_session'] = name
        except Exception as e:
            logger.debug("SessionHL: %s", e)
        return res

    def kill_zone_activity(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Uchambuzi wa shughuli za Kill Zone"""
        res = {'active': False, 'name': '', 'activity_score': 0.0,
               'kill_zones': {}}
        if not _ok(df, 10): return res
        try:
            h = datetime.utcnow().hour
            for name, (start, end) in self.KILL_ZONES.items():
                active = start <= h < end
                atr_v  = _atr(df)
                last_r = float(df.iloc[-1]['high'] - df.iloc[-1]['low'])
                score  = _div(last_r, atr_v) * (1.5 if active else 1.0)
                res['kill_zones'][name] = {'active': active, 'score': round(score, 3)}
                if active:
                    res['active'] = True
                    res['name']   = name
                    res['activity_score'] = round(score, 3)
        except Exception as e:
            logger.debug("KillZone: %s", e)
        return res

    def manipulation_detection(self, df: pd.DataFrame,
                                 lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """Gundua ishara za udanganyifu wa bei (Manipulation)"""
        res = {'manipulation_detected': False, 'type': 'NONE',
               'probability': 0.0, 'description': ''}
        if not _ok(df, lookback + 5): return res
        try:
            w     = df.iloc[-lookback:]
            last3 = df.iloc[-3:]
            atr_v = _atr(df)
            # Uthibitisho 1: Spike kubwa na kurudi haraka
            for i in range(len(last3)-1, -1, -1):
                candle = last3.iloc[i]
                rng    = float(candle['high'] - candle['low'])
                body   = abs(float(candle['close']) - float(candle['open']))
                wick_r = rng - body
                if rng > atr_v * 3.0 and body < rng * 0.25:
                    res['manipulation_detected'] = True
                    res['type']        = 'PRICE_SPIKE'
                    res['probability'] = min(1.0, rng / (atr_v * 3) * 0.7)
                    res['description'] = 'Spike kubwa na wick ndefu — ishara ya uwezekano wa stop hunt'
                    return res
            # Uthibitisho 2: Equal highs/lows zilizofagiwa
            last   = df.iloc[-1]
            prev10 = df.iloc[-12:-2]
            if float(last['high']) > float(prev10['high'].max()) * 1.001 and \
               float(last['close']) < float(prev10['high'].max()):
                res['manipulation_detected'] = True
                res['type']        = 'FALSE_BREAKOUT_BEAR'
                res['probability'] = 0.75
                res['description'] = 'Kuvunja juu ya resistance kisha kurudi — bear trap'
                return res
            if float(last['low']) < float(prev10['low'].min()) * 0.999 and \
               float(last['close']) > float(prev10['low'].min()):
                res['manipulation_detected'] = True
                res['type']        = 'FALSE_BREAKOUT_BULL'
                res['probability'] = 0.75
                res['description'] = 'Kuvunja chini ya support kisha kurudi — bull trap'
        except Exception as e:
            logger.debug("Manipulation: %s", e)
        return res

    def iceberg_orders(self, df: pd.DataFrame, window: int = 10) -> Dict[str, Any]:
        """Gundua Iceberg orders — volume kubwa lakini mwendo mdogo"""
        res = {'detected': False, 'side': 'NONE', 'confidence': 0.0}
        if not _ok(df, window + 5) or 'tick_volume' not in df.columns: return res
        try:
            sub   = df.iloc[-window:]
            atr_v = _atr(df)
            avg_v = float(sub['tick_volume'].mean())
            high_v_bars = sub[sub['tick_volume'] > avg_v * 2.0]
            if len(high_v_bars) < 2: return res
            range_hv = float(high_v_bars['high'].max() - high_v_bars['low'].min())
            if range_hv < atr_v * 0.35:
                # Volume kubwa lakini mwendo mdogo = ishara ya iceberg
                net_dir = float((high_v_bars['close'] - high_v_bars['open']).sum())
                side    = 'BUY' if net_dir > 0 else 'SELL'
                conf    = min(1.0, float(high_v_bars['tick_volume'].mean()) / (avg_v * 2))
                res.update({'detected': True, 'side': side, 'confidence': round(conf, 3)})
        except Exception as e:
            logger.debug("Iceberg: %s", e)
        return res

    def spoofing(self, df: pd.DataFrame, window: int = 5) -> Dict[str, Any]:
        """Gundua spoofing — mwendo mkali usiolingana na volume"""
        res = {'detected': False, 'side': 'NONE', 'confidence': 0.0}
        if not _ok(df, window + 5) or 'tick_volume' not in df.columns: return res
        try:
            sub    = df.iloc[-window:]
            avg_v  = float(df.iloc[-30:-window]['tick_volume'].mean()) if len(df) >= 30 else float(sub['tick_volume'].mean())
            atr_v  = _atr(df)
            last   = df.iloc[-1]
            rng    = float(last['high'] - last['low'])
            vol    = float(last['tick_volume'])
            # Spoofing: mwendo mkali (> 2 ATR) na volume ndogo
            if rng > atr_v * 2.0 and vol < avg_v * 0.4:
                dir_= 'UP' if float(last['close']) > float(last['open']) else 'DOWN'
                conf = min(1.0, rng / (atr_v * 2) * 0.6)
                res.update({'detected': True, 'side': dir_, 'confidence': round(conf, 3)})
        except Exception as e:
            logger.debug("Spoofing: %s", e)
        return res

# ==============================================================================
# SECTION 8: ORDER BLOCK & FVG DETECTOR (Liquidity-side)
# ==============================================================================

class StructureDetector:
    """OBs, FVGs, Breaker Blocks, Market Structure (kutoka mtazamo wa liquidity)"""

    def order_blocks(self, df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK,
                      body_mult: float = 1.6) -> Dict[str, Any]:
        """Gundua Order Blocks za bullish na bearish"""
        res = {'bullish_obs': [], 'bearish_obs': [],
               'nearest_bull_ob': None, 'nearest_bear_ob': None}
        if not _ok(df, lookback + 5): return res
        try:
            w    = df.iloc[-(lookback+1):-1].copy().reset_index(drop=True)
            n    = len(w)
            body = (w['close'] - w['open']).abs()
            avg  = body.rolling(20, min_periods=5).mean()
            atr_s= _atr_series(w)
            cp   = float(df['close'].iloc[-1])
            bull_obs = []; bear_obs = []
            for i in range(3, n-2):
                bv = float(body.iloc[i])
                av = float(avg.iloc[i]) if pd.notna(avg.iloc[i]) else 0
                if av <= 0 or bv < body_mult * av: continue
                is_bull = float(w.iloc[i]['close']) > float(w.iloc[i]['open'])
                atr_v   = float(atr_s.iloc[i]) if pd.notna(atr_s.iloc[i]) else bv
                # Displacement check
                if i + 1 < n:
                    nb = abs(float(w.iloc[i+1]['close']) - float(w.iloc[i+1]['open']))
                    disp = nb > atr_v * 0.40
                else: disp = False
                ob = {
                    'type': 'bull' if is_bull else 'bear',
                    'high': float(w.iloc[i]['high']), 'low': float(w.iloc[i]['low']),
                    'mid':  float((w.iloc[i]['high'] + w.iloc[i]['low']) / 2),
                    'body': bv, 'strength': round(_div(bv, av), 2),
                    'displacement': disp, 'distance': round(abs(cp - float(w.iloc[i]['mid'])), 6),
                }
                if is_bull: bull_obs.append(ob)
                else:       bear_obs.append(ob)
            bull_obs.sort(key=lambda o: (o['displacement'], o['strength']), reverse=True)
            bear_obs.sort(key=lambda o: (o['displacement'], o['strength']), reverse=True)
            res.update({
                'bullish_obs':    bull_obs[:10], 'bearish_obs': bear_obs[:10],
                'nearest_bull_ob': next((o for o in bull_obs if o['high'] < cp), None),
                'nearest_bear_ob': next((o for o in bear_obs if o['low']  > cp), None),
            })
        except Exception as e:
            logger.debug("OBs: %s", e)
        return res

    def fair_value_gaps(self, df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK,
                         min_gap_ratio: float = 0.10) -> Dict[str, Any]:
        """Gundua Fair Value Gaps — bullish na bearish"""
        res = {'bullish_fvgs': [], 'bearish_fvgs': [],
               'nearest_bull_fvg': None, 'nearest_bear_fvg': None}
        if not _ok(df, lookback + 5): return res
        try:
            w    = df.iloc[-(lookback+2):-1].copy().reset_index(drop=True)
            n    = len(w)
            atr_v= _atr(df); min_g = atr_v * min_gap_ratio
            cp   = float(df['close'].iloc[-1])
            bull = []; bear = []
            for i in range(2, n):
                c1 = w.iloc[i-2]; c2 = w.iloc[i-1]; c3 = w.iloc[i]
                # Bullish FVG: c3.low > c1.high
                if float(c3['low']) > float(c1['high']):
                    gap = float(c3['low']) - float(c1['high'])
                    if gap >= min_g:
                        bull.append({
                            'gap_low': float(c1['high']), 'gap_high': float(c3['low']),
                            'gap_size': round(gap, 6),
                            'class': 'A' if gap/atr_v >= 0.8 else 'B' if gap/atr_v >= 0.4 else 'C',
                            'displacement': abs(float(c2['close'])-float(c2['open'])) >= atr_v * 0.35,
                            'distance': round(abs(cp - (float(c1['high'])+float(c3['low']))/2), 6),
                        })
                # Bearish FVG: c3.high < c1.low
                elif float(c3['high']) < float(c1['low']):
                    gap = float(c1['low']) - float(c3['high'])
                    if gap >= min_g:
                        bear.append({
                            'gap_low': float(c3['high']), 'gap_high': float(c1['low']),
                            'gap_size': round(gap, 6),
                            'class': 'A' if gap/atr_v >= 0.8 else 'B' if gap/atr_v >= 0.4 else 'C',
                            'displacement': abs(float(c2['close'])-float(c2['open'])) >= atr_v * 0.35,
                            'distance': round(abs(cp - (float(c1['low'])+float(c3['high']))/2), 6),
                        })
            bull.sort(key=lambda f: (f['class'], -f['gap_size']))
            bear.sort(key=lambda f: (f['class'], -f['gap_size']))
            res.update({
                'bullish_fvgs':    bull[:10], 'bearish_fvgs': bear[:10],
                'nearest_bull_fvg': next((f for f in bull if f['gap_high'] < cp), None),
                'nearest_bear_fvg': next((f for f in bear if f['gap_low']  > cp), None),
            })
        except Exception as e:
            logger.debug("FVGs: %s", e)
        return res

    def breaker_blocks(self, df: pd.DataFrame,
                        lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """Gundua Breaker Blocks — OBs zilizovunjwa zikifanya kazi kinyume"""
        res = {'bullish_breakers': [], 'bearish_breakers': []}
        if not _ok(df, lookback + 5): return res
        try:
            obs  = self.order_blocks(df, lookback)
            cp   = float(df['close'].iloc[-1])
            bull_b = []; bear_b = []
            # Bull OBs zilizovunjwa chini = bearish breakers
            for ob in obs['bullish_obs']:
                if cp < ob['low'] * 0.998:
                    bear_b.append({**ob, 'breaker_type': 'bearish_breaker',
                                    'test_level': ob['mid']})
            # Bear OBs zilizovunjwa juu = bullish breakers
            for ob in obs['bearish_obs']:
                if cp > ob['high'] * 1.002:
                    bull_b.append({**ob, 'breaker_type': 'bullish_breaker',
                                    'test_level': ob['mid']})
            res.update({'bullish_breakers': bull_b[:5], 'bearish_breakers': bear_b[:5]})
        except Exception as e:
            logger.debug("BreakerBlocks: %s", e)
        return res

    def market_structure_shift(self, df: pd.DataFrame,
                                 lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """Gundua Market Structure Shift, CHoCH, BOS"""
        res = {'current_structure': 'RANGING', 'choch': None, 'mss': None,
               'bos_detected': False, 'bos_direction': None,
               'swing_highs': [], 'swing_lows': [], 'trend_score': 0.0}
        if not _ok(df, lookback + 5): return res
        try:
            w  = df.iloc[-lookback:].copy().reset_index(drop=True)
            n  = len(w)
            sh, sl = _find_swings(w, 3, 3)
            if len(sh) < 2 or len(sl) < 2: return res
            hh = hl = lh = ll = 0
            for i in range(1, len(sh)):
                c = float(w.iloc[sh[i]]['high']); p = float(w.iloc[sh[i-1]]['high'])
                if c > p: hh += 1
                else:     lh += 1
            for i in range(1, len(sl)):
                c = float(w.iloc[sl[i]]['low']); p = float(w.iloc[sl[i-1]]['low'])
                if c > p: hl += 1
                else:     ll += 1
            bull = hh + hl; bear = lh + ll; tot = max(bull + bear, 1)
            score = (bull - bear) / tot
            if score >= 0.5:    struct = 'UPTREND'
            elif score <= -0.5: struct = 'DOWNTREND'
            else:               struct = 'RANGING'
            atr_v  = _atr(df)
            last_sh = float(w.iloc[sh[-1]]['high']); last_sl = float(w.iloc[sl[-1]]['low'])
            cp = float(df['close'].iloc[-1]); eps = atr_v * 0.014
            choch = None; bos = None; bos_dir = None
            body  = abs(float(df['close'].iloc[-1]) - float(df['open'].iloc[-1]))
            if struct == 'UPTREND'   and cp < last_sl - eps: choch = 'BEARISH_CHOCH'
            elif struct == 'DOWNTREND' and cp > last_sh + eps: choch = 'BULLISH_CHOCH'
            if body >= atr_v * 0.38:
                if cp > last_sh + eps: bos = True; bos_dir = 'UP'
                elif cp < last_sl - eps: bos = True; bos_dir = 'DOWN'
            mss = None
            if choch == 'BULLISH_CHOCH' and bos_dir == 'UP':  mss = 'BUY'
            elif choch == 'BEARISH_CHOCH' and bos_dir == 'DOWN': mss = 'SELL'
            res.update({
                'current_structure': struct, 'choch': choch, 'mss': mss,
                'bos_detected': bos is not None, 'bos_direction': bos_dir,
                'swing_highs': [float(w.iloc[i]['high']) for i in sh[-5:]],
                'swing_lows':  [float(w.iloc[i]['low'])  for i in sl[-5:]],
                'trend_score': round(score, 3),
                'hh': hh, 'hl': hl, 'lh': lh, 'll': ll,
                'last_sh': last_sh, 'last_sl': last_sl,
            })
        except Exception as e:
            logger.debug("MSS: %s", e)
        return res


# ==============================================================================
# SECTION 9: ADVANCED ANALYSIS ENGINE
# ==============================================================================

class AdvancedEngine:
    """Composite Man, RSI Divergence, Smart Traps, Wyckoff, Confluence"""

    def rsi_divergence(self, df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK,
                        rsi_period: int = 14) -> Dict[str, Any]:
        """Regular na Hidden RSI Divergence"""
        res = {'regular_bullish': False, 'regular_bearish': False,
               'hidden_bullish': False,  'hidden_bearish': False,
               'rsi_current': 50.0, 'strength': 0.0, 'description': ''}
        if not _ok(df, lookback + rsi_period + 5): return res
        try:
            w  = df.iloc[-lookback:].copy()
            d  = w['close'].diff()
            g  = d.clip(lower=0).rolling(rsi_period, min_periods=1).mean()
            l  = (-d).clip(lower=0).rolling(rsi_period, min_periods=1).mean()
            rs = g / (l + EPS)
            rsi_s = 100 - 100 / (1 + rs)
            cur_rsi = float(rsi_s.iloc[-1])
            res['rsi_current'] = round(cur_rsi, 2)
            # Gundua peaks na valleys za bei na RSI
            price_vals = w['close'].values.astype(float)
            rsi_vals   = rsi_s.values.astype(float)
            if _SCIPY:
                p_peaks,  _ = find_peaks(price_vals,  distance=5)
                p_valleys,_ = find_peaks(-price_vals, distance=5)
                r_peaks,  _ = find_peaks(rsi_vals,    distance=5)
                r_valleys,_ = find_peaks(-rsi_vals,   distance=5)
            else:
                def _peaks(a):
                    return [i for i in range(1, len(a)-1) if a[i-1]<a[i]>a[i+1]]
                def _valleys(a):
                    return [i for i in range(1, len(a)-1) if a[i-1]>a[i]<a[i+1]]
                p_peaks  = _peaks(price_vals);  p_valleys = _valleys(price_vals)
                r_peaks  = _peaks(rsi_vals);    r_valleys = _valleys(rsi_vals)
            # Regular Bullish: bei LL, RSI HL
            if len(p_valleys) >= 2 and len(r_valleys) >= 2:
                pv1 = price_vals[p_valleys[-2]]; pv2 = price_vals[p_valleys[-1]]
                rv1 = rsi_vals[r_valleys[-2]]  ; rv2 = rsi_vals[r_valleys[-1]]
                if pv2 < pv1 and rv2 > rv1:
                    res['regular_bullish'] = True
                    res['strength'] = round(_div(rv2-rv1, abs(pv2-pv1)+EPS) * 0.5, 3)
                    res['description'] = 'Bullish Divergence: bei LL, RSI HL'
                elif pv2 > pv1 and rv2 < rv1:
                    res['regular_bearish'] = True
                    res['strength'] = round(_div(rv1-rv2, abs(pv2-pv1)+EPS) * 0.5, 3)
                    res['description'] = 'Bearish Divergence: bei HH, RSI LH'
            # Hidden Divergence
            if len(p_valleys) >= 2 and len(r_valleys) >= 2:
                pv1 = price_vals[p_valleys[-2]]; pv2 = price_vals[p_valleys[-1]]
                rv1 = rsi_vals[r_valleys[-2]]  ; rv2 = rsi_vals[r_valleys[-1]]
                if pv2 > pv1 and rv2 < rv1:
                    res['hidden_bullish'] = True
                if pv2 < pv1 and rv2 > rv1:
                    res['hidden_bearish'] = True
        except Exception as e:
            logger.debug("RSI_Div: %s", e)
        return res

    def composite_man_phase(self, df: pd.DataFrame,
                              lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """Awamu ya Composite Man (Wyckoff/ICT) — ukusanyaji, usambazaji, nk."""
        res = {'phase': 'UNKNOWN', 'confidence': 0.0,
               'expected_move': 'NONE', 'evidence': []}
        if not _ok(df, lookback + 5): return res
        try:
            w    = df.iloc[-lookback:].copy()
            atr_v= _atr(df)
            rng  = float(w['high'].max() - w['low'].min())
            cp   = float(df['close'].iloc[-1])
            hi   = float(w['high'].max()); lo = float(w['low'].min())
            mid  = (hi + lo) / 2
            has_v= 'tick_volume' in w.columns
            evidence = []
            # Phase ya ukusanyaji: bei karibu na chini, volume inapungua
            if cp < mid and cp < lo + rng * 0.30:
                if has_v:
                    v_first = float(w.iloc[:lookback//2]['tick_volume'].mean())
                    v_last  = float(w.iloc[lookback//2:]['tick_volume'].mean())
                    if v_last < v_first * 0.80:
                        phase = 'ACCUMULATION'; conf = 0.75
                        evidence.append('Volume inapungua karibu na chini = ukusanyaji')
                    else:
                        phase = 'POSSIBLE_ACCUMULATION'; conf = 0.50
                else:
                    phase = 'POSSIBLE_ACCUMULATION'; conf = 0.40
            # Phase ya usambazaji: bei karibu na juu, volume inapungua
            elif cp > mid and cp > hi - rng * 0.30:
                if has_v:
                    v_first = float(w.iloc[:lookback//2]['tick_volume'].mean())
                    v_last  = float(w.iloc[lookback//2:]['tick_volume'].mean())
                    if v_last < v_first * 0.80:
                        phase = 'DISTRIBUTION'; conf = 0.75
                        evidence.append('Volume inapungua karibu na juu = usambazaji')
                    else:
                        phase = 'POSSIBLE_DISTRIBUTION'; conf = 0.50
                else:
                    phase = 'POSSIBLE_DISTRIBUTION'; conf = 0.40
            # Markup au Markdown
            elif cp > mid + rng * 0.15:
                phase = 'MARKUP'; conf = 0.60
                evidence.append('Bei iko juu ya katikati — markup phase')
            elif cp < mid - rng * 0.15:
                phase = 'MARKDOWN'; conf = 0.60
                evidence.append('Bei iko chini ya katikati — markdown phase')
            else:
                phase = 'RANGING'; conf = 0.45
                evidence.append('Bei iko katikati — ranging/reaccumulation')
            expected = {'ACCUMULATION': 'UP', 'POSSIBLE_ACCUMULATION': 'UP',
                        'DISTRIBUTION': 'DOWN', 'POSSIBLE_DISTRIBUTION': 'DOWN',
                        'MARKUP': 'UP', 'MARKDOWN': 'DOWN', 'RANGING': 'NONE'}.get(phase, 'NONE')
            res.update({'phase': phase, 'confidence': conf,
                         'expected_move': expected, 'evidence': evidence})
        except Exception as e:
            logger.debug("CompMan: %s", e)
        return res

    def smart_money_traps(self, df: pd.DataFrame,
                           lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """Mitego ya Smart Money — Bull/Bear Traps, False Breakouts"""
        res = {'bull_trap': False, 'bear_trap': False, 'false_breakout': False,
               'trap_detected': False, 'dominant_trap': 'NONE', 'probability': 0.0}
        if not _ok(df, lookback + 5): return res
        try:
            w    = df.iloc[-lookback:].copy()
            hi   = float(w.iloc[:-3]['high'].max())
            lo   = float(w.iloc[:-3]['low'].min())
            last3= df.iloc[-3:]
            atr_v= _atr(df)
            recent_hi = float(last3['high'].max())
            recent_lo = float(last3['low'].min())
            recent_cl = float(df['close'].iloc[-1])
            # Bull Trap: bei ilivunja juu kisha kurudi chini
            if recent_hi > hi + atr_v * 0.1 and recent_cl < hi:
                res['bull_trap'] = True; res['false_breakout'] = True
                res['trap_detected'] = True; res['dominant_trap'] = 'BULL_TRAP'
                res['probability'] = min(0.9, _div(recent_hi - hi, atr_v) * 0.6)
            # Bear Trap: bei ilivunja chini kisha kurudi juu
            elif recent_lo < lo - atr_v * 0.1 and recent_cl > lo:
                res['bear_trap'] = True; res['false_breakout'] = True
                res['trap_detected'] = True; res['dominant_trap'] = 'BEAR_TRAP'
                res['probability'] = min(0.9, _div(lo - recent_lo, atr_v) * 0.6)
        except Exception as e:
            logger.debug("SmartTraps: %s", e)
        return res

    def liquidity_run_targets(self, df: pd.DataFrame,
                               lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """Malengo ya liquidity run — ambapo bei inaweza kwenda kufagia ukwasi"""
        res = {'targets_above': [], 'targets_below': [], 'primary_target': None,
               'run_direction': 'NONE', 'run_probability': 0.0}
        if not _ok(df, lookback + 5): return res
        try:
            w   = df.iloc[-lookback:].copy().reset_index(drop=True)
            sh, sl = _find_swings(w, 3, 3)
            cp  = float(df['close'].iloc[-1])
            atr_v = _atr(df)
            above = sorted([float(w.iloc[i]['high']) for i in sh if float(w.iloc[i]['high']) > cp + atr_v])
            below = sorted([float(w.iloc[i]['low'])  for i in sl if float(w.iloc[i]['low'])  < cp - atr_v], reverse=True)
            # Kadiria mwelekeo wa run kulingana na structure ya hivi karibuni
            bull_count = sum(1 for i in range(1, len(sh)) if float(w.iloc[sh[i]]['high']) > float(w.iloc[sh[i-1]]['high']))
            bear_count = sum(1 for i in range(1, len(sl)) if float(w.iloc[sl[i]]['low'])  < float(w.iloc[sl[i-1]]['low']))
            tot = max(bull_count + bear_count, 1)
            bull_prob = bull_count / tot; bear_prob = bear_count / tot
            if bull_prob > bear_prob + 0.2:
                direction = 'UP'; prob = bull_prob
                primary = above[0] if above else None
            elif bear_prob > bull_prob + 0.2:
                direction = 'DOWN'; prob = bear_prob
                primary = below[0] if below else None
            else:
                direction = 'NONE'; prob = 0.5; primary = None
            res.update({
                'targets_above': above[:5], 'targets_below': below[:5],
                'primary_target': primary, 'run_direction': direction,
                'run_probability': round(prob, 3),
            })
        except Exception as e:
            logger.debug("LiqRunTargets: %s", e)
        return res

    def confluence_score(self, df: pd.DataFrame,
                          lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """
        Alama ya confluence — makubaliano ya ishara zote.
        Score 0-100. >= 70 = nguvu kubwa. >= 85 = kitaasisi.
        """
        res = {'score': 50.0, 'direction': 'NEUTRAL', 'trade_quality': 'POOR',
               'bull_score': 0.0, 'bear_score': 0.0, 'components': {}}
        if not _ok(df, lookback + 10): return res
        try:
            bull = 0.0; bear = 0.0
            comps: Dict[str, Any] = {}
            atr_v = _atr(df)
            cp    = float(df['close'].iloc[-1])

            # 1. Trend (EMA alignment)
            if _ok(df, 200):
                e20 = float(df['close'].ewm(span=20, adjust=False).mean().iloc[-1])
                e50 = float(df['close'].ewm(span=50, adjust=False).mean().iloc[-1])
                e200= float(df['close'].ewm(span=200, adjust=False).mean().iloc[-1])
                if cp > e20 > e50 > e200: bull += 20; comps['ema_trend'] = 'BULLISH'
                elif cp < e20 < e50 < e200: bear += 20; comps['ema_trend'] = 'BEARISH'
                else: comps['ema_trend'] = 'MIXED'

            # 2. RSI
            d  = df['close'].diff()
            g  = d.clip(lower=0).rolling(14, min_periods=1).mean()
            l  = (-d).clip(lower=0).rolling(14, min_periods=1).mean()
            rs = g / (l + EPS)
            rsi_v = float((100 - 100/(1+rs)).iloc[-1])
            comps['rsi'] = round(rsi_v, 1)
            if rsi_v < 35:   bull += 15; comps['rsi_signal'] = 'OVERSOLD'
            elif rsi_v > 65: bear += 15; comps['rsi_signal'] = 'OVERBOUGHT'
            elif rsi_v < 50: bull +=  8; comps['rsi_signal'] = 'BELOW_MID'
            else:            bear +=  8; comps['rsi_signal'] = 'ABOVE_MID'

            # 3. MACD
            if _ok(df, 30):
                ef = df['close'].ewm(span=12, adjust=False).mean()
                es = df['close'].ewm(span=26, adjust=False).mean()
                ml = ef - es; ms = ml.ewm(span=9, adjust=False).mean()
                mh = float((ml - ms).iloc[-1])
                comps['macd_hist'] = round(mh, 6)
                if mh > 0: bull += 10; comps['macd'] = 'BULL'
                else:      bear += 10; comps['macd'] = 'BEAR'

            # 4. Volume pressure
            if 'tick_volume' in df.columns and _ok(df, 30):
                recent_v = float(df.iloc[-5:]['tick_volume'].mean())
                avg_v    = float(df.iloc[-30:-5]['tick_volume'].mean())
                pc       = float(df['close'].iloc[-1] - df['open'].iloc[-1])
                if recent_v > avg_v * 1.3:
                    if pc > 0: bull += 12; comps['volume'] = 'BULL_SPIKE'
                    else:      bear += 12; comps['volume'] = 'BEAR_SPIKE'
                else:
                    comps['volume'] = 'NORMAL'

            # 5. Structure (swing points)
            w = df.iloc[-lookback:].copy().reset_index(drop=True)
            sh, sl = _find_swings(w, 3, 3)
            if len(sh) >= 2 and len(sl) >= 2:
                hh = sum(1 for i in range(1, len(sh)) if float(w.iloc[sh[i]]['high']) > float(w.iloc[sh[i-1]]['high']))
                ll = sum(1 for i in range(1, len(sl)) if float(w.iloc[sl[i]]['low'])  < float(w.iloc[sl[i-1]]['low']))
                hl = sum(1 for i in range(1, len(sl)) if float(w.iloc[sl[i]]['low'])  > float(w.iloc[sl[i-1]]['low']))
                lh = sum(1 for i in range(1, len(sh)) if float(w.iloc[sh[i]]['high']) < float(w.iloc[sh[i-1]]['high']))
                bull_pts = hh + hl; bear_pts = lh + ll
                bull += bull_pts * 3; bear += bear_pts * 3
                comps['structure'] = {'hh': hh, 'hl': hl, 'lh': lh, 'll': ll}

            # Normalize 0-100
            total = max(bull + bear, 1)
            bull_pct = (bull / total) * 100
            bear_pct = (bear / total) * 100
            score = bull_pct if bull > bear else 100 - bull_pct
            direction = 'BULLISH' if bull > bear + 5 else 'BEARISH' if bear > bull + 5 else 'NEUTRAL'
            quality   = ('INSTITUTIONAL' if score >= 85 else
                          'STRONG'        if score >= 70 else
                          'MODERATE'      if score >= 55 else 'POOR')
            res.update({
                'score': round(score, 1), 'direction': direction, 'trade_quality': quality,
                'bull_score': round(bull_pct, 1), 'bear_score': round(bear_pct, 1),
                'components': comps,
            })
        except Exception as e:
            logger.debug("ConfluenceScore: %s", e)
        return res

    def accumulation_distribution(self, df: pd.DataFrame,
                                    lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
        """Uchambuzi wa ukusanyaji/usambazaji — ADL indicator"""
        res = {'ad_current': 0.0, 'ad_trend': 'FLAT', 'signal': 'NEUTRAL',
               'divergence': False}
        if not _ok(df, lookback + 2) or 'tick_volume' not in df.columns: return res
        try:
            w  = df.iloc[-lookback:].copy()
            hl = w['high'] - w['low']
            mfm= ((w['close'] - w['low']) - (w['high'] - w['close'])) / (hl + EPS)
            mfv= mfm * w['tick_volume']
            adl= mfv.cumsum()
            cur = float(adl.iloc[-1])
            slope= _lr_slope(adl.values[-5:]) if len(adl) >= 5 else 0
            trend = 'RISING' if slope > 0.1 else 'FALLING' if slope < -0.1 else 'FLAT'
            # Divergence: bei vs ADL
            pc  = float(w['close'].iloc[-1] - w['close'].iloc[0])
            div = (pc < 0 and cur > 0) or (pc > 0 and cur < 0)
            signal = 'BUY' if trend == 'RISING' and cur > 0 else 'SELL' if trend == 'FALLING' and cur < 0 else 'NEUTRAL'
            res.update({'ad_current': round(cur, 2), 'ad_trend': trend,
                         'signal': signal, 'divergence': div})
        except Exception as e:
            logger.debug("AccDist: %s", e)
        return res

# ==============================================================================
# SECTION 10: LIQUIDITY SCORE ENGINE
# ==============================================================================

class LiquidityScoreEngine:
    """Hesabu alama ya jumla ya ukwasi (0-100)"""

    def compute(self, df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK,
                 components: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Alama kamili ya ukwasi:
          - Volume Activity  (25 pts)
          - Sweep Activity   (20 pts)
          - Structure        (20 pts)
          - OB/FVG Quality   (15 pts)
          - Session Timing   (10 pts)
          - Volatility       (10 pts)
        """
        c = components or {}
        score = 0.0; details = {}

        try:
            # 1. Volume Activity
            if 'tick_volume' in df.columns and _ok(df, 30):
                rv = float(df.iloc[-5:]['tick_volume'].mean())
                av = float(df.iloc[-30:-5]['tick_volume'].mean())
                v_ratio = _div(rv, av, 1.0)
                v_score = _clip(v_ratio * 12, 0, 25)
                score += v_score; details['volume_activity'] = round(v_score, 1)
            else:
                score += 12; details['volume_activity'] = 12.0

            # 2. Sweep Activity
            sweeps = c.get('sweeps', {})
            if sweeps.get('BUY') or sweeps.get('SELL'):
                sw_score = 15 + min(5, sweeps.get('sweep_count', 0) * 2)
            else:
                sw_score = 5
            score += sw_score; details['sweep_activity'] = float(sw_score)

            # 3. Structure
            mss = c.get('market_structure', {})
            struct = mss.get('current_structure', 'RANGING')
            s_score = 18 if struct in ('UPTREND','DOWNTREND') else 10 if mss.get('choch') else 8
            score += s_score; details['structure'] = float(s_score)

            # 4. OB/FVG Quality
            obs = c.get('order_blocks', {}); fvgs = c.get('fvg', {})
            has_ob  = bool(obs.get('nearest_bull_ob') or obs.get('nearest_bear_ob'))
            has_fvg = bool(fvgs.get('nearest_bull_fvg') or fvgs.get('nearest_bear_fvg'))
            of_score = (15 if has_ob and has_fvg else 10 if has_ob or has_fvg else 4)
            score += of_score; details['ob_fvg_quality'] = float(of_score)

            # 5. Session Timing
            h = datetime.utcnow().hour
            kz = any(s <= h < e for s, e in [(7,9),(13,15),(13,16),(0,2),(15,17)])
            t_score = 10 if kz else 5
            score += t_score; details['session_timing'] = float(t_score)

            # 6. Volatility
            atr_v = _atr(df)
            atr_s = _atr_series(df)
            if not atr_s.empty and len(atr_s) >= 20:
                hist = atr_s.dropna()
                pct  = float((hist < atr_v).mean())
                vol_score = _clip(pct * 10, 2, 10)
            else:
                vol_score = 5
            score += vol_score; details['volatility'] = round(vol_score, 1)

            final = _clip(score, 0, 100)
            quality = ('EXCELLENT' if final >= 80 else
                        'GOOD'      if final >= 65 else
                        'MODERATE'  if final >= 45 else 'POOR')
            return {'score': round(final, 1), 'quality': quality, 'details': details}

        except Exception as e:
            logger.debug("LiqScore: %s", e)
            return {'score': 50.0, 'quality': 'MODERATE', 'details': {}}


# ==============================================================================
# SECTION 11: LIQUIDITY ENGINE — INJINI KUU
# ==============================================================================

class LiquidityEngine:
    """
    ============================================================================
    LiquidityEngine v10.0 — Injini Kuu ya Ukwasi (Institutional Grade)
    ============================================================================

    Inaunganisha vipengele vyote:
      CoreIndicators    → ATR, RSI, VWAP, CVD, Volume Profile
      FlowEngine        → Liquidity Pressure, Order Flow Shift, Absorption
      SweepEngine       → Sweeps, Stop Runs, Equal H/L, Internal/External
      ZoneEngine        → Imbalance Zones, Clusters, Premium/Discount, Fibonacci
      SessionEngine     → Sessions, Kill Zones, Manipulation, Iceberg, Spoofing
      StructureDetector → Order Blocks, FVGs, Breaker Blocks, MSS
      AdvancedEngine    → Wyckoff, RSI Div, Smart Traps, Confluence, Liquidity Run
      LiquidityScoreEngine → Alama kamili ya ukwasi (0-100)

    MATUMIZI:
      >>> engine = LiquidityEngine(lookback=100)
      >>> snap   = engine.get_snapshot(df)
      >>> full   = engine.get_full_analysis(df)
    """

    def __init__(self, lookback: int = DEFAULT_LOOKBACK,
                  atr_period: int = ATR_PERIOD,
                  volume_bins: int = VOLUME_BINS,
                  verbose: bool = False):
        self.lookback     = lookback
        self.atr_period   = atr_period
        self.volume_bins  = volume_bins
        if verbose:
            logger.setLevel(logging.DEBUG)

        self.core    = CoreIndicators(atr_period)
        self.flow    = FlowEngine()
        self.sweeps  = SweepEngine()
        self.zones   = ZoneEngine()
        self.session = SessionEngine()
        self.struct  = StructureDetector()
        self.adv     = AdvancedEngine()
        self.scorer  = LiquidityScoreEngine()

    # ── Core Indicators ─────────────────────────────────────────────────────────

    def compute_atr(self, df: pd.DataFrame) -> float:
        return self.core.atr(normalize_df(df))

    def compute_rsi(self, df: pd.DataFrame, period: int = 14) -> float:
        return self.core.rsi(normalize_df(df), period)

    def compute_vwap(self, df: pd.DataFrame) -> Dict:
        return self.core.vwap(normalize_df(df))

    def compute_cvd(self, df: pd.DataFrame) -> Dict:
        return self.core.cvd(normalize_df(df), self.lookback)

    def compute_volume_profile(self, df: pd.DataFrame) -> Dict:
        return self.core.volume_profile(normalize_df(df), self.volume_bins, self.lookback)

    def detect_poc_magnetism(self, df: pd.DataFrame, poc: Optional[float] = None) -> Dict:
        """Mvuto wa POC — bei inakaribia POC?"""
        d = normalize_df(df)
        if poc is None:
            vp = self.compute_volume_profile(d)
            poc = vp.get('poc')
        if poc is None:
            return {'distance_from_poc': 0.0, 'magnetism_strength': 0.0, 'direction': 'NONE'}
        cp    = float(d['close'].iloc[-1])
        atr_v = self.core.atr(d)
        dist  = abs(cp - poc)
        mag   = _clip(_div(dist, atr_v * 3), 0, 1)
        return {'distance_from_poc': round(dist, 6), 'magnetism_strength': round(mag, 3),
                 'direction': 'DOWN_TO_POC' if cp > poc else 'UP_TO_POC', 'poc': poc,
                 'atr_units': round(_div(dist, atr_v), 3)}

    def compute_volatility_percentile(self, df: pd.DataFrame) -> float:
        d = normalize_df(df); s = self.core.atr_series(d).dropna()
        return _percentile_rank(s.iloc[:-1], float(s.iloc[-1])) if not s.empty else 50.0

    def volatility_regime(self, df: pd.DataFrame) -> str:
        d = normalize_df(df)
        atr_s = _atr_series(d); atr_c = self.core.atr(d)
        atr_l = float(atr_s.rolling(self.lookback, min_periods=self.lookback//2).mean().iloc[-1]) if len(atr_s) >= self.lookback//2 else atr_c
        if atr_l < EPS: return 'NORMAL'
        r = _div(atr_c, atr_l)
        return 'LOW' if r < 0.70 else 'HIGH' if r >= 1.30 else 'NORMAL'

    # ── Flow & Sweep ────────────────────────────────────────────────────────────

    def detect_liquidity_pressure(self, df: pd.DataFrame) -> Dict:
        return self.flow.liquidity_pressure(normalize_df(df), self.lookback)

    def detect_order_flow_shift(self, df: pd.DataFrame) -> Dict:
        return self.flow.order_flow_shift(normalize_df(df))

    def detect_absorption(self, df: pd.DataFrame) -> Dict:
        return self.flow.absorption(normalize_df(df))

    def detect_sweeps(self, df: pd.DataFrame) -> Dict:
        return self.sweeps.detect_sweeps(normalize_df(df), self.lookback)

    def detect_stop_runs(self, df: pd.DataFrame) -> Dict:
        return self.sweeps.stop_runs(normalize_df(df))

    def detect_external_sweep_confirmation(self, df: pd.DataFrame) -> Dict:
        return self.sweeps.sweep_confirmation(normalize_df(df), self.lookback)

    def detect_equal_highs_lows(self, df: pd.DataFrame) -> Dict:
        return self.sweeps.equal_highs_lows(normalize_df(df), self.lookback)

    def detect_internal_external_probes(self, df: pd.DataFrame) -> Dict:
        return self.sweeps.internal_external_probes(normalize_df(df), self.lookback)

    # ── Zones ───────────────────────────────────────────────────────────────────

    def detect_imbalance_zones(self, df: pd.DataFrame) -> List[Dict]:
        return self.zones.imbalance_zones(normalize_df(df), self.lookback)

    def detect_liquidity_clusters(self, df: pd.DataFrame) -> List[Dict]:
        return self.zones.liquidity_clusters(normalize_df(df), self.lookback)

    def detect_premium_discount(self, df: pd.DataFrame) -> Dict:
        return self.zones.premium_discount(normalize_df(df), self.lookback)

    def compute_fibonacci_levels(self, df: pd.DataFrame) -> Dict:
        return self.zones.fibonacci_levels(normalize_df(df), self.lookback)

    def compute_swing_levels(self, df: pd.DataFrame) -> Dict:
        return self.zones.swing_levels(normalize_df(df), self.lookback)

    def compute_liquidity_gradient(self, df: pd.DataFrame) -> Dict:
        return self.zones.liquidity_gradient(normalize_df(df), self.lookback)

    # ── Session & Manipulation ──────────────────────────────────────────────────

    def detect_session_highs_lows(self, df: pd.DataFrame) -> Dict:
        return self.session.session_highs_lows(normalize_df(df))

    def detect_kill_zone_activity(self, df: pd.DataFrame) -> Dict:
        return self.session.kill_zone_activity(normalize_df(df))

    def detect_manipulation(self, df: pd.DataFrame) -> Dict:
        return self.session.manipulation_detection(normalize_df(df), self.lookback)

    def detect_iceberg_orders(self, df: pd.DataFrame) -> Dict:
        return self.session.iceberg_orders(normalize_df(df))

    def detect_spoofing(self, df: pd.DataFrame) -> Dict:
        return self.session.spoofing(normalize_df(df))

    # ── Structure ───────────────────────────────────────────────────────────────

    def detect_order_blocks(self, df: pd.DataFrame) -> Dict:
        return self.struct.order_blocks(normalize_df(df), self.lookback)

    def detect_fair_value_gaps(self, df: pd.DataFrame) -> Dict:
        return self.struct.fair_value_gaps(normalize_df(df), self.lookback)

    def detect_breaker_blocks(self, df: pd.DataFrame) -> Dict:
        return self.struct.breaker_blocks(normalize_df(df), self.lookback)

    def detect_market_structure_shift(self, df: pd.DataFrame) -> Dict:
        return self.struct.market_structure_shift(normalize_df(df), self.lookback)

    # ── Advanced ────────────────────────────────────────────────────────────────

    def detect_rsi_divergence(self, df: pd.DataFrame) -> Dict:
        return self.adv.rsi_divergence(normalize_df(df), self.lookback)

    def detect_composite_man_phase(self, df: pd.DataFrame) -> Dict:
        return self.adv.composite_man_phase(normalize_df(df), self.lookback)

    def detect_smart_money_traps(self, df: pd.DataFrame) -> Dict:
        return self.adv.smart_money_traps(normalize_df(df), self.lookback)

    def analyze_liquidity_run(self, df: pd.DataFrame) -> Dict:
        return self.adv.liquidity_run_targets(normalize_df(df), self.lookback)

    def compute_confluence_score(self, df: pd.DataFrame) -> Dict:
        return self.adv.confluence_score(normalize_df(df), self.lookback)

    def detect_accumulation_distribution(self, df: pd.DataFrame) -> Dict:
        return self.adv.accumulation_distribution(normalize_df(df), self.lookback)

    def liquidity_score(self, df: pd.DataFrame,
                         components: Optional[Dict] = None) -> Dict:
        return self.scorer.compute(normalize_df(df), self.lookback, components)

    # ── SNAPSHOT (kwa STRUCTURE_ENGINE.py) ─────────────────────────────────────

    def get_snapshot(self, df: pd.DataFrame,
                      lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        Snapshot kamili kwa STRUCTURE_ENGINE.py na wengine.
        Inajumuisha: sweeps, poc, vwap, liquidity_score, order_flow_shift,
        imbalance_zones, premium_discount, market_structure, pools_top_zones,
        manipulation, na zaidi.
        """
        d   = normalize_df(df)
        lb  = lookback or self.lookback
        if not _ok(d, MIN_DATA_BARS):
            return {'liquidity_score': {'score': 50.0, 'quality': 'MODERATE'},
                    'sweeps': {}, 'poc': {}, 'vwap': {}, 'order_flow_shift': {},
                    'imbalance_zones': [], 'premium_discount': {},
                    'pools_top_zones': [], 'manipulation': {}}
        snap: Dict[str, Any] = {}
        # ── Sweeps ─────────────────────────────────────────────────────────
        snap['sweeps']                = self.detect_sweeps(d)
        # ── Volume Profile + POC ───────────────────────────────────────────
        vp = self.core.volume_profile(d, self.volume_bins, lb)
        snap['poc']                   = {'price': vp.get('poc'), 'strength': vp.get('poc_strength')}
        snap['value_area']            = {'low': vp.get('value_area_low'), 'high': vp.get('value_area_high')}
        snap['pools_top_zones']       = vp.get('top_zones', [])
        snap['hvn']                   = vp.get('hvn', [])
        snap['lvn']                   = vp.get('lvn', [])
        # ── VWAP ──────────────────────────────────────────────────────────
        snap['vwap']                  = self.core.vwap(d)
        # ── Order Flow ────────────────────────────────────────────────────
        snap['order_flow_shift']      = self.flow.order_flow_shift(d)
        snap['liquidity_pressure']    = self.flow.liquidity_pressure(d, lb)
        snap['absorption']            = self.flow.absorption(d)
        snap['cvd']                   = self.core.cvd(d, lb)
        # ── Zones ─────────────────────────────────────────────────────────
        snap['imbalance_zones']       = self.zones.imbalance_zones(d, lb)
        snap['premium_discount']      = self.zones.premium_discount(d, lb)
        snap['fibonacci']             = self.zones.fibonacci_levels(d, lb)
        snap['liquidity_clusters']    = self.zones.liquidity_clusters(d, lb)
        snap['swing_levels']          = self.zones.swing_levels(d, lb)
        # ── Sweeps & Sessions ─────────────────────────────────────────────
        snap['stop_runs']             = self.sweeps.stop_runs(d)
        snap['equal_highs_lows']      = self.sweeps.equal_highs_lows(d, lb)
        snap['internal_external']     = self.sweeps.internal_external_probes(d, lb)
        snap['session_highs_lows']    = self.session.session_highs_lows(d)
        snap['kill_zone']             = self.session.kill_zone_activity(d)
        # ── Manipulation ─────────────────────────────────────────────────
        snap['manipulation']          = self.session.manipulation_detection(d, lb)
        snap['iceberg']               = self.session.iceberg_orders(d)
        snap['spoofing']              = self.session.spoofing(d)
        # ── Structure ────────────────────────────────────────────────────
        snap['order_blocks']          = self.struct.order_blocks(d, lb)
        snap['fvg']                   = self.struct.fair_value_gaps(d, lb)
        snap['breaker_blocks']        = self.struct.breaker_blocks(d, lb)
        snap['market_structure']      = self.struct.market_structure_shift(d, lb)
        # ── Advanced ─────────────────────────────────────────────────────
        snap['rsi_divergence']        = self.adv.rsi_divergence(d, lb)
        snap['composite_man']         = self.adv.composite_man_phase(d, lb)
        snap['smart_traps']           = self.adv.smart_money_traps(d, lb)
        snap['liquidity_run']         = self.adv.liquidity_run_targets(d, lb)
        snap['confluence']            = self.adv.confluence_score(d, lb)
        snap['accumulation_dist']     = self.adv.accumulation_distribution(d, lb)
        snap['poc_magnetism']         = self.detect_poc_magnetism(d, vp.get('poc'))
        snap['volatility_regime']     = self.volatility_regime(d)
        snap['volatility_percentile'] = self.compute_volatility_percentile(d)
        snap['atr']                   = self.core.atr(d)
        snap['rsi']                   = self.core.rsi(d)
        # ── Liquidity Score (last — inatumia components) ──────────────────
        snap['liquidity_score']       = self.scorer.compute(d, lb, snap)
        snap['timestamp']             = datetime.utcnow().isoformat()
        return snap

    def get_full_analysis(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Uchambuzi kamili zaidi — inajumuisha get_snapshot + extra layers"""
        d    = normalize_df(df)
        snap = self.get_snapshot(d)
        return {
            'snapshot':          snap,
            'order_blocks':      snap.get('order_blocks', {}),
            'fvg':               snap.get('fvg', {}),
            'market_structure':  snap.get('market_structure', {}),
            'wyckoff':           snap.get('composite_man', {}),
            'confluence':        snap.get('confluence', {}),
            'liquidity_run':     snap.get('liquidity_run', {}),
            'smart_traps':       snap.get('smart_traps', {}),
            'rsi_divergence':    snap.get('rsi_divergence', {}),
            'analysis_timestamp': datetime.utcnow().isoformat(),
        }


# ==============================================================================
# SECTION 12: MULTI-SYMBOL SCANNER
# ==============================================================================

class LiquidityScanner:
    """Scan symbols zote 9 kwa wakati mmoja"""

    SYMBOLS = ["XAUUSDm","BTCUSDm","USTECm","US30m","SP500m",
               "EURUSDm","GBPUSDm","USDJPYm","VOLATILITY75"]

    def __init__(self, lookback: int = DEFAULT_LOOKBACK):
        self._engine = LiquidityEngine(lookback=lookback)
        self._lock   = threading.Lock()
        self._cache: Dict[str, Dict] = {}

    def scan_symbol(self, symbol: str, df: pd.DataFrame) -> Dict[str, Any]:
        snap = self._engine.get_snapshot(df)
        snap['symbol'] = symbol
        with self._lock:
            self._cache[symbol] = snap
        return snap

    def scan_all(self, data: Dict[str, pd.DataFrame]) -> Dict[str, Dict]:
        results: Dict[str, Dict] = {}
        lock = threading.Lock()

        def _run(sym: str):
            df = data.get(sym)
            if df is None or len(df) < MIN_DATA_BARS: return
            s = self.scan_symbol(sym, df)
            with lock: results[sym] = s

        threads = [threading.Thread(target=_run, args=(s,), daemon=True)
                   for s in self.SYMBOLS if s in data]
        for t in threads: t.start()
        for t in threads: t.join(timeout=60)
        return results

    def get_cached(self, symbol: str) -> Optional[Dict]:
        return self._cache.get(symbol)

# ==============================================================================
# SECTION 13: PUBLIC API (module-level functions)
# ==============================================================================

_default_engine: Optional[LiquidityEngine] = None
_api_lock = threading.Lock()

def _engine(lookback: int = DEFAULT_LOOKBACK) -> LiquidityEngine:
    global _default_engine
    with _api_lock:
        if _default_engine is None:
            _default_engine = LiquidityEngine(lookback=lookback)
    return _default_engine

def get_snapshot(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
    """API: Snapshot kamili ya ukwasi"""
    return LiquidityEngine(lookback=lookback).get_snapshot(df)

def get_full_analysis(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict[str, Any]:
    """API: Uchambuzi kamili"""
    return LiquidityEngine(lookback=lookback).get_full_analysis(df)

def get_liquidity_score(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict:
    """API: Alama ya ukwasi peke yake"""
    return _engine(lookback).liquidity_score(normalize_df(df))

def get_sweeps(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict:
    """API: Sweeps na stop runs"""
    e = _engine(lookback)
    d = normalize_df(df)
    return {**e.detect_sweeps(d), 'stop_runs': e.detect_stop_runs(d)}

def get_order_blocks(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict:
    """API: Order Blocks"""
    return _engine(lookback).detect_order_blocks(normalize_df(df))

def get_fair_value_gaps(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict:
    """API: Fair Value Gaps"""
    return _engine(lookback).detect_fair_value_gaps(normalize_df(df))

def get_market_structure(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict:
    """API: Market Structure Shift"""
    return _engine(lookback).detect_market_structure_shift(normalize_df(df))

def get_confluence(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict:
    """API: Confluence Score"""
    return _engine(lookback).compute_confluence_score(normalize_df(df))

def get_wyckoff_phase(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict:
    """API: Composite Man Phase (Wyckoff)"""
    return _engine(lookback).detect_composite_man_phase(normalize_df(df))

def get_liquidity_run_targets(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict:
    """API: Liquidity Run Targets"""
    return _engine(lookback).analyze_liquidity_run(normalize_df(df))

def get_smart_money_traps(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict:
    """API: Smart Money Traps"""
    return _engine(lookback).detect_smart_money_traps(normalize_df(df))

def get_rsi_divergence(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict:
    """API: RSI Divergence"""
    return _engine(lookback).detect_rsi_divergence(normalize_df(df))

def get_premium_discount(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict:
    """API: Premium/Discount/Equilibrium"""
    return _engine(lookback).detect_premium_discount(normalize_df(df))

def get_vwap(df: pd.DataFrame) -> Dict:
    """API: VWAP + SD Bands"""
    return _engine().compute_vwap(normalize_df(df))

def get_volume_profile(df: pd.DataFrame, lookback: int = DEFAULT_LOOKBACK) -> Dict:
    """API: Volume Profile + POC"""
    return _engine(lookback).compute_volume_profile(normalize_df(df))

# ==============================================================================
# SECTION 14: SELF-TEST & __MAIN__
# ==============================================================================

def _run_self_test():
    print("\n" + "="*70)
    print("  LIQUIDITY_ENGINE.PY — SELF-TEST (48 tests)")
    print("="*70)

    np.random.seed(42)
    n = 500
    prices = pd.Series(2000.0 + np.cumsum(np.random.randn(n) * 2.5))
    noise  = np.random.randn(n) * 0.5
    df = pd.DataFrame({
        'time':        pd.date_range(end=datetime.utcnow(), periods=n, freq='5min'),
        'open':        prices + noise,
        'high':        prices + np.abs(np.random.randn(n)) * 4 + 0.5,
        'low':         prices - np.abs(np.random.randn(n)) * 4 - 0.5,
        'close':       prices,
        'tick_volume': np.random.randint(200, 10000, n).astype(float),
        'spread':      np.random.uniform(0.1, 0.5, n),
    })
    df['high'] = df[['open','high','close']].max(axis=1)
    df['low']  = df[['open','low', 'close']].min(axis=1)

    engine = LiquidityEngine(lookback=100, verbose=False)
    passed = 0; failed = 0

    tests = [
        # Core Indicators
        ("compute_atr",              lambda: engine.compute_atr(df)),
        ("compute_rsi",              lambda: engine.compute_rsi(df)),
        ("compute_vwap",             lambda: engine.compute_vwap(df)),
        ("compute_cvd",              lambda: engine.compute_cvd(df)),
        ("compute_volume_profile",   lambda: engine.compute_volume_profile(df)),
        ("detect_poc_magnetism",     lambda: engine.detect_poc_magnetism(df)),
        ("compute_volatility_pct",   lambda: engine.compute_volatility_percentile(df)),
        ("volatility_regime",        lambda: engine.volatility_regime(df)),
        # Flow
        ("detect_liquidity_pressure",lambda: engine.detect_liquidity_pressure(df)),
        ("detect_order_flow_shift",  lambda: engine.detect_order_flow_shift(df)),
        ("detect_absorption",        lambda: engine.detect_absorption(df)),
        # Sweeps
        ("detect_sweeps",            lambda: engine.detect_sweeps(df)),
        ("detect_stop_runs",         lambda: engine.detect_stop_runs(df)),
        ("sweep_confirmation",       lambda: engine.detect_external_sweep_confirmation(df)),
        ("equal_highs_lows",         lambda: engine.detect_equal_highs_lows(df)),
        ("internal_external_probes", lambda: engine.detect_internal_external_probes(df)),
        # Zones
        ("detect_imbalance_zones",   lambda: engine.detect_imbalance_zones(df)),
        ("detect_liquidity_clusters",lambda: engine.detect_liquidity_clusters(df)),
        ("detect_premium_discount",  lambda: engine.detect_premium_discount(df)),
        ("compute_fibonacci_levels", lambda: engine.compute_fibonacci_levels(df)),
        ("compute_swing_levels",     lambda: engine.compute_swing_levels(df)),
        ("compute_liquidity_gradient",lambda: engine.compute_liquidity_gradient(df)),
        # Session & Manipulation
        ("detect_session_highs_lows",lambda: engine.detect_session_highs_lows(df)),
        ("detect_kill_zone_activity",lambda: engine.detect_kill_zone_activity(df)),
        ("detect_manipulation",      lambda: engine.detect_manipulation(df)),
        ("detect_iceberg_orders",    lambda: engine.detect_iceberg_orders(df)),
        ("detect_spoofing",          lambda: engine.detect_spoofing(df)),
        # Structure
        ("detect_order_blocks",      lambda: engine.detect_order_blocks(df)),
        ("detect_fair_value_gaps",   lambda: engine.detect_fair_value_gaps(df)),
        ("detect_breaker_blocks",    lambda: engine.detect_breaker_blocks(df)),
        ("detect_market_structure",  lambda: engine.detect_market_structure_shift(df)),
        # Advanced
        ("detect_rsi_divergence",    lambda: engine.detect_rsi_divergence(df)),
        ("composite_man_phase",      lambda: engine.detect_composite_man_phase(df)),
        ("smart_money_traps",        lambda: engine.detect_smart_money_traps(df)),
        ("analyze_liquidity_run",    lambda: engine.analyze_liquidity_run(df)),
        ("compute_confluence_score", lambda: engine.compute_confluence_score(df)),
        ("detect_accum_dist",        lambda: engine.detect_accumulation_distribution(df)),
        # Score
        ("liquidity_score",          lambda: engine.liquidity_score(df)),
        # Snapshot
        ("get_snapshot",             lambda: engine.get_snapshot(df)),
        ("get_full_analysis",        lambda: engine.get_full_analysis(df)),
        # Module-level API
        ("API: get_snapshot",        lambda: get_snapshot(df)),
        ("API: get_sweeps",          lambda: get_sweeps(df)),
        ("API: get_order_blocks",    lambda: get_order_blocks(df)),
        ("API: get_fair_value_gaps", lambda: get_fair_value_gaps(df)),
        ("API: get_market_structure",lambda: get_market_structure(df)),
        ("API: get_confluence",      lambda: get_confluence(df)),
        ("API: get_wyckoff_phase",   lambda: get_wyckoff_phase(df)),
        ("API: get_full_analysis",   lambda: get_full_analysis(df)),
    ]

    for name, fn in tests:
        try:
            r = fn()
            info = ""
            if isinstance(r, dict):
                info = f"keys={list(r.keys())[:3]}..."
            elif isinstance(r, list):
                info = f"count={len(r)}"
            elif isinstance(r, (int, float)):
                info = f"val={r:.4f}"
            elif isinstance(r, str):
                info = f"val={r}"
            print(f"  [OK] {name:<38} {info}")
            passed += 1
        except Exception as e:
            print(f"  [!!] {name:<38} ERROR: {e}")
            failed += 1

    print("\n" + "="*70)
    print(f"  Matokeo: {passed}/{len(tests)} PASSED"
          + (f"  ❌ {failed} FAILED" if failed else "  ✓ ALL PASSED"))
    print("="*70)

    # Snapshot key fields validation
    snap = engine.get_snapshot(df)
    required_keys = ['sweeps','poc','vwap','order_flow_shift','imbalance_zones',
                      'premium_discount','pools_top_zones','manipulation',
                      'liquidity_score','market_structure','order_blocks','fvg']
    missing = [k for k in required_keys if k not in snap]
    if missing:
        print(f"\n  ⚠️  Snapshot ina keys zinazokosekana: {missing}")
    else:
        print("\n  ✓ Snapshot keys kamili — inafaa kwa STRUCTURE_ENGINE.py")

    ls = snap.get('liquidity_score', {})
    print(f"  Alama ya Ukwasi: {ls.get('score', 0):.1f} / 100  [{ls.get('quality','?')}]")
    print("="*70 + "\n")


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]

    if not args or args[0] == "test":
        _run_self_test()

    elif args[0] == "snapshot" and len(args) >= 2:
        print(f"\nSnapshot ya {args[1]} — inahitaji data halisi")

    elif args[0] == "scan":
        print("Scan ya symbols zote — inahitaji data halisi")

    else:
        print("MATUMIZI:")
        print("  python LIQUIDITY_ENGINE.py test")
        print("  python LIQUIDITY_ENGINE.py snapshot XAUUSDm")
        print("  python LIQUIDITY_ENGINE.py scan")
