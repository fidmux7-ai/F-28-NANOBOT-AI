#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
LIQUIDITY_ENGINE_ULTIMATE.py — NanoBot AI Institutional Liquidity Engine v12.0
================================================================================
Toleo   : 12.0.0
Mwandishi: NanoBot AI Core Team
Tarehe  : 2026

VIPENGELE VIKUU (60+ analyses):
  VWAP Session + Anchored + SD Bands (1/2/3 sigma)
  Volume Profile: POC, VAH, VAL, HVN, LVN, TPO, Single Prints
  CVD + Divergence + Hidden Divergence + Delta Exhaustion
  ORDER BOOK APPROXIMATION ENGINE (mpya) — inakadiriwa muundo wa DOM
  MARKET HEATMAP ENGINE (mpya) — thermal map ya bei
  KALMAN FILTER ORDER FLOW SMOOTHER (mpya)
  ADAPTIVE VOLATILITY REGIME ENGINE (mpya) — GARCH-inspired
  INSTITUTIONAL FOOTPRINT ENGINE (mpya) — nyayo za taasisi
  LIQUIDITY LIFECYCLE ENGINE (mpya) — Formation->Triggering->Completion
  BSL/SSL/EQH/EQL/Round Number pools
  Sweep Detection: External/Turtle Soup/Stop Run
  Market Maker Model (ICT): Consolidation/Expansion/Retracement/Continuation
  Silver Bullet Window Detection
  VSA: Stopping Volume/No Supply/Upthrust/Spring/Climax
  Auction Market Theory: Fair Value/Acceptance/Rejection
  Smart Money Traps: Bull/Bear Trap/Fakeout/Inducement
  RSI + MACD + Volume-Price Divergence
  Capital Protection Index 99.99999% (9-factor)
  Confluence Score TIER_1/2/3/4
  Order Blocks + FVG + Breaker Blocks + BPR

MATUMIZI:
    from LIQUIDITY_ENGINE_ULTIMATE import LiquidityEngine
    engine = LiquidityEngine(lookback=100)
    snap   = engine.get_snapshot(df, symbol="XAUUSDm")
    full   = engine.get_full_analysis(df, symbol="XAUUSDm")
================================================================================
"""
from __future__ import annotations
import math, logging, threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
import numpy as np
import pandas as pd

try:
    from scipy.signal import argrelextrema, find_peaks
    _SCIPY = True
except ImportError:
    _SCIPY = False

try:
    import CONFIG as cfg; _CFG = True
except ImportError:
    _CFG = False

try:
    from SYMBOL_INFO import PipEngine; PIP = PipEngine(); _SYMINFO = True
except ImportError:
    _SYMINFO = False
    class _FP:
        _P={"EURUSD":0.0001,"EURUSDm":0.0001,"GBPUSD":0.0001,"GBPUSDm":0.0001,
            "USDJPY":0.01,"USDJPYm":0.01,"XAUUSD":0.1,"XAUUSDm":0.1,
            "BTCUSD":1.0,"BTCUSDm":1.0,"USTECH":1.0,"USTECHm":1.0,
            "US30":1.0,"US30m":1.0,"USOil":0.01,
            "Volatility 75 Index":0.01,"Volatility 90 Index":0.01}
        def pip_size(self,s): return self._P.get(s,0.0001)
        def price_to_pips(self,s,dist): return abs(dist)/(self._P.get(s,0.0001)+1e-10)
    PIP=_FP()

logger=logging.getLogger("NanoBot_LIQ_ULTIMATE")
if not logger.handlers:
    _h=logging.StreamHandler()
    _h.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)-8s %(name)s: %(message)s"))
    logger.addHandler(_h)
logger.setLevel(logging.WARNING)

EPS=1e-10; DEFAULT_LOOKBACK=100; ATR_PERIOD=14; VP_BINS=100
MIN_BARS=30; HEATMAP_BINS=60; OB_BINS=80

# ==============================================================================
# SECTION 1: UTILITIES
# ==============================================================================

def _ok(df,n=MIN_BARS): return df is not None and len(df)>=n
def _div(a,b,d=0.0): return float(a/b) if abs(b)>EPS else d
def _clip(v,lo=0.0,hi=1.0): return float(max(lo,min(hi,v)))
def _lr_slope(y):
    n=len(y)
    if n<2: return 0.0
    x=np.arange(n,dtype=float)
    d=n*np.dot(x,x)-np.sum(x)**2
    return float((n*np.dot(x,y)-np.sum(x)*np.sum(y))/d) if abs(d)>EPS else 0.0
def _percentile_rank(s,val):
    v=s.dropna().values; return float(np.sum(v<=val)/len(v)*100) if len(v) else 50.0

def normalize_df(df):
    if df is None or df.empty: return pd.DataFrame()
    df=df.copy(); rename={}
    for c in df.columns:
        cl=str(c).lower().strip()
        if cl in('open','o'): rename[c]='open'
        elif cl in('high','h'): rename[c]='high'
        elif cl in('low','l'): rename[c]='low'
        elif cl in('close','c','price'): rename[c]='close'
        elif 'vol' in cl or 'tick' in cl: rename[c]='tick_volume'
        elif cl in('time','date','datetime'): rename[c]='time'
    df=df.rename(columns=rename)
    if 'volume' in df.columns and 'tick_volume' not in df.columns:
        df=df.rename(columns={'volume':'tick_volume'})
    if 'tick_volume' not in df.columns: df['tick_volume']=1.0
    for c in('open','high','low','close','tick_volume'):
        if c in df.columns: df[c]=pd.to_numeric(df[c],errors='coerce')
    return df.dropna(subset=['open','high','low','close'])

def _atr_series(df,p=ATR_PERIOD):
    if not _ok(df,p+2): return pd.Series(dtype=float)
    h=df['high']; l=df['low']; pc=df['close'].shift(1)
    tr=pd.concat([h-l,(h-pc).abs(),(l-pc).abs()],axis=1).max(axis=1)
    return tr.ewm(com=p-1,adjust=False).mean()

def _atr(df,p=ATR_PERIOD):
    s=_atr_series(df,p)
    if s.empty: return float((df['high']-df['low']).mean()) if _ok(df,2) else 0.001
    v=s.dropna(); return float(v.iloc[-1]) if not v.empty else 0.001

def _find_swings(df,left=3,right=3):
    if not _ok(df,left+right+2): return [],[]
    h=df['high'].values.astype(float); l=df['low'].values.astype(float); n=len(df)
    if _SCIPY:
        order=max(left,right)
        sh=[i for i in argrelextrema(h,np.greater_equal,order=order)[0] if left<=i<n-right]
        sl=[i for i in argrelextrema(l,np.less_equal,order=order)[0] if left<=i<n-right]
    else:
        sh,sl=[],[]
        for i in range(left,n-right):
            if all(h[i]>=h[j] for j in range(max(0,i-left),min(n,i+right+1)) if j!=i): sh.append(i)
            if all(l[i]<=l[j] for j in range(max(0,i-left),min(n,i+right+1)) if j!=i): sl.append(i)
    return sh,sl

def _pip_size(symbol):
    if _SYMINFO: return PIP.pip_size(symbol)
    fb={"EURUSD":0.0001,"EURUSDm":0.0001,"GBPUSD":0.0001,"GBPUSDm":0.0001,
        "USDJPY":0.01,"USDJPYm":0.01,"XAUUSD":0.1,"XAUUSDm":0.1,
        "BTCUSD":1.0,"BTCUSDm":1.0,"USTECH":1.0,"USTECHm":1.0,
        "US30":1.0,"US30m":1.0,"USOil":0.01,
        "Volatility 75 Index":0.01,"Volatility 90 Index":0.01}
    return fb.get(symbol,0.0001)

# ==============================================================================
# SECTION 2: DATA CLASSES
# ==============================================================================

@dataclass
class LiquidityPool:
    pool_type:str; price:float; strength:float; touches:int=0
    is_swept:bool=False; sweep_bar:int=0; volume_est:float=0.0
    equal_levels:bool=False; run_target:bool=False; distance_atr:float=0.0
    def quality(self):
        s=self.strength
        if self.equal_levels: s=min(1.0,s*1.25)
        if self.touches>=2: s=min(1.0,s*1.10)
        if self.is_swept: s*=0.15
        if self.run_target: s=min(1.0,s*1.15)
        return round(s,3)

@dataclass
class VolumeProfileResult:
    poc:float=0.0; vah:float=0.0; val:float=0.0; poc_strength:float=0.0
    hvn:List=field(default_factory=list); lvn:List=field(default_factory=list)
    top_zones:List=field(default_factory=list); vpoc_migrating:bool=False
    vpoc_direction:str="FLAT"; single_prints:List=field(default_factory=list)
    profile_shape:str="NORMAL"; value_area_width:float=0.0; balanced:bool=True

@dataclass
class VWAPResult:
    vwap:float=0.0; upper_1sd:float=0.0; upper_2sd:float=0.0; upper_3sd:float=0.0
    lower_1sd:float=0.0; lower_2sd:float=0.0; lower_3sd:float=0.0; std:float=0.0
    price_vs_vwap:str="ABOVE"; sd_position:float=0.0; deviation_level:str="NORMAL"
    mean_reverting:bool=False; anchored_vwap:float=0.0; price_change_pct:float=0.0

@dataclass
class CVDResult:
    current:float=0.0; trend:str="FLAT"; divergence:bool=False; hidden_div:bool=False
    exhaustion:bool=False; series_20:List=field(default_factory=list)
    strength:float=0.0; slope:float=0.0; delta_per_bar:float=0.0

@dataclass
class OrderBookApprox:
    """Approximated order book from OHLCV chart — no real DOM needed."""
    bid_ask_imbalance:float=0.0; estimated_bid_wall:float=0.0
    estimated_ask_wall:float=0.0; stop_cluster_above:float=0.0
    stop_cluster_below:float=0.0; absorbed_buy_volume:float=0.0
    absorbed_sell_volume:float=0.0; large_order_detected:bool=False
    large_order_side:str="NONE"; large_order_price:float=0.0
    iceberg_probability:float=0.0; spoofing_probability:float=0.0
    market_depth_score:float=0.0; liquidity_imbalance_pct:float=0.0
    dominant_side:str="NEUTRAL"; ob_quality:str="NORMAL"
    estimated_spread_pips:float=0.0

@dataclass
class HeatmapResult:
    """Market activity heatmap approximated from volume density."""
    hot_zones:List=field(default_factory=list)
    cold_zones:List=field(default_factory=list)
    thermal_grid:List=field(default_factory=list)
    peak_activity_price:float=0.0; lowest_activity_price:float=0.0
    activity_centroid:float=0.0; thermal_asymmetry:float=0.0
    magnet_zone_hi:float=0.0; magnet_zone_lo:float=0.0
    heatmap_direction:str="NEUTRAL"

@dataclass
class InstitutionalFootprint:
    """Institutional buying/selling footprints detected in chart."""
    absorption_detected:bool=False; absorption_side:str="NONE"; absorption_strength:float=0.0
    exhaustion_detected:bool=False; exhaustion_side:str="NONE"; exhaustion_strength:float=0.0
    delta_divergence:bool=False; delta_divergence_dir:str="NONE"
    volume_anomaly:bool=False; anomaly_score:float=0.0
    smart_money_direction:str="NEUTRAL"; footprint_confidence:float=0.0
    lifecycle_stage:str="UNKNOWN"

@dataclass
class LiquidityLifecycle:
    """Full lifecycle: Formation->Accumulation->Triggering->Post_Sweep->Completion"""
    stage:str="FORMATION"; direction:str="NEUTRAL"; pool_formed_at:float=0.0
    accumulation_bars:int=0; trigger_price:float=0.0; post_sweep_target:float=0.0
    completion_pct:float=0.0; confidence:float=0.0; bars_since_trigger:int=0
    expected_move_pips:float=0.0

@dataclass
class SweepResult:
    occurred:bool=False; direction:str="NONE"; sweep_type:str="NONE"; strength:float=0.0
    volume_confirm:bool=False; reversal_started:bool=False; displacement:bool=False
    swept_level:float=0.0; rejection_pips:float=0.0; reversal_signal:str="NONE"

@dataclass
class OrderFlowResult:
    shift_detected:bool=False; shift_direction:str="NONE"; absorption:bool=False
    exhaustion:bool=False; displacement:bool=False; pressure:float=0.0
    dominant_side:str="NEUTRAL"; buy_pct:float=50.0; sell_pct:float=50.0
    large_order_est:bool=False; dark_pool_signal:bool=False; confidence:float=0.0
    kalman_pressure:float=0.0; raw_pressure:float=0.0

@dataclass
class MarketMakerCycle:
    phase:str="UNKNOWN"; direction:str="NEUTRAL"; manipulation_done:bool=False
    displacement_done:bool=False; retracement_level:float=0.0
    ote_zone_hi:float=0.0; ote_zone_lo:float=0.0; run_target:float=0.0
    confidence:float=0.0; silver_bullet:bool=False; cycle_age_bars:int=0

@dataclass
class VSAResult:
    signal:str="NEUTRAL"; bar_type:str="NORMAL"; spread:str="NORMAL"
    volume_type:str="NORMAL"; effort_result:str="BALANCED"
    composite_man:str="NEUTRAL"; strength:float=0.0; description:str=""

@dataclass
class AuctionTheoryResult:
    fair_value:float=0.0; accepted:bool=False; rejected:bool=False
    auction_type:str="NEUTRAL"; rotational:bool=False; trending:bool=False
    profile_shape:str="NORMAL"; initiative_buyers:bool=False
    initiative_sellers:bool=False; responsive_buyers:bool=False; responsive_sellers:bool=False

@dataclass
class VolatilityRegimeResult:
    """GARCH-inspired adaptive volatility regime — no external library needed."""
    regime:str="NORMAL"; current_vol:float=0.0; historical_vol:float=0.0
    vol_ratio:float=1.0; percentile:float=50.0; vol_trend:str="FLAT"
    estimated_garch_vol:float=0.0; persistence:float=0.0
    regime_bars:int=0; next_regime_prob:Dict=field(default_factory=dict)

@dataclass
class CapitalProtectionIndex:
    overall_score:float=0.0; liquidity_risk:float=0.0; execution_risk:float=0.0
    reversal_risk:float=0.0; manipulation_risk:float=0.0; sweep_risk:float=0.0
    spread_risk:float=0.0; session_risk:float=0.0; volatility_risk:float=0.0
    capital_protected:float=99.99999; max_safe_risk_pct:float=0.01
    recommended_lot_mult:float=1.0; trade_quality_tier:str="AVOID"
    hard_stop:bool=False; hard_stop_reason:str=""; risk_warnings:List=field(default_factory=list)
    def is_safe_to_trade(self): return not self.hard_stop and self.overall_score>=45.0
    def tier(self):
        if self.overall_score>=75: return "TIER_1"
        elif self.overall_score>=55: return "TIER_2"
        elif self.overall_score>=40: return "TIER_3"
        return "AVOID"

@dataclass
class LiquiditySnapshot:
    symbol:str; timestamp:datetime; current_price:float=0.0; atr:float=0.0
    vwap:VWAPResult=field(default_factory=VWAPResult)
    volume_profile:VolumeProfileResult=field(default_factory=VolumeProfileResult)
    cvd:CVDResult=field(default_factory=CVDResult)
    sweeps:SweepResult=field(default_factory=SweepResult)
    order_flow:OrderFlowResult=field(default_factory=OrderFlowResult)
    order_book_approx:OrderBookApprox=field(default_factory=OrderBookApprox)
    heatmap:HeatmapResult=field(default_factory=HeatmapResult)
    inst_footprint:InstitutionalFootprint=field(default_factory=InstitutionalFootprint)
    liq_lifecycle:LiquidityLifecycle=field(default_factory=LiquidityLifecycle)
    volatility_regime:VolatilityRegimeResult=field(default_factory=VolatilityRegimeResult)
    bsl_pools:List=field(default_factory=list); ssl_pools:List=field(default_factory=list)
    eqh_pools:List=field(default_factory=list); eql_pools:List=field(default_factory=list)
    run_target_above:float=0.0; run_target_below:float=0.0
    run_probability_bull:float=0.0; run_probability_bear:float=0.0
    premium_discount:Dict=field(default_factory=dict); equilibrium:float=0.0
    ote_zone_hi:float=0.0; ote_zone_lo:float=0.0
    market_maker:MarketMakerCycle=field(default_factory=MarketMakerCycle)
    vsa:VSAResult=field(default_factory=VSAResult)
    auction:AuctionTheoryResult=field(default_factory=AuctionTheoryResult)
    market_structure:Dict=field(default_factory=dict)
    order_blocks:Dict=field(default_factory=dict); fvg:Dict=field(default_factory=dict)
    breaker_blocks:Dict=field(default_factory=dict)
    manipulation:Dict=field(default_factory=dict); dark_pool:Dict=field(default_factory=dict)
    rsi_divergence:Dict=field(default_factory=dict)
    macd_divergence:Dict=field(default_factory=dict)
    volume_divergence:Dict=field(default_factory=dict)
    smart_traps:Dict=field(default_factory=dict); session_data:Dict=field(default_factory=dict)
    kill_zone:Dict=field(default_factory=dict); imbalance_zones:List=field(default_factory=list)
    fibonacci:Dict=field(default_factory=dict); liquidity_score:Dict=field(default_factory=dict)
    confluence_score:Dict=field(default_factory=dict)
    capital_protection:CapitalProtectionIndex=field(default_factory=CapitalProtectionIndex)
    poc:Dict=field(default_factory=dict); order_flow_shift:Dict=field(default_factory=dict)
    pools_top_zones:List=field(default_factory=list)

    def to_dict(self):
        return {
            'sweeps':{'bear_sweep':self.sweeps.occurred and self.sweeps.direction=='DOWN',
                      'bull_sweep':self.sweeps.occurred and self.sweeps.direction=='UP',
                      'sweep_strength':self.sweeps.strength,'sweep_type':self.sweeps.sweep_type,
                      'reversal_signal':self.sweeps.reversal_signal},
            'poc':{'price':self.volume_profile.poc,'poc_strength':self.volume_profile.poc_strength},
            'vwap':{'vwap':self.vwap.vwap,'price_relative_to_vwap':self.vwap.price_vs_vwap,
                    'sd_position':self.vwap.sd_position,'deviation_level':self.vwap.deviation_level},
            'order_flow_shift':{'shift':self.order_flow.shift_detected,'to':self.order_flow.shift_direction,
                                'pressure':self.order_flow.pressure,'absorption':self.order_flow.absorption},
            'imbalance_zones':self.imbalance_zones,'premium_discount':self.premium_discount,
            'pools_top_zones':self.pools_top_zones,'manipulation':self.manipulation,
            'liquidity_score':self.liquidity_score,'market_structure':self.market_structure,
            'order_blocks':self.order_blocks,'fvg':self.fvg,'rsi_divergence':self.rsi_divergence,
            'capital_protection':{'score':self.capital_protection.overall_score,
                                   'tier':self.capital_protection.tier(),
                                   'hard_stop':self.capital_protection.hard_stop,
                                   'protected_pct':self.capital_protection.capital_protected},
            'run_target_above':self.run_target_above,'run_target_below':self.run_target_below,
            'run_prob_bull':self.run_probability_bull,'run_prob_bear':self.run_probability_bear,
            'market_maker':{'phase':self.market_maker.phase,'direction':self.market_maker.direction,
                             'manipulation_done':self.market_maker.manipulation_done,
                             'confidence':self.market_maker.confidence},
            'vsa':{'signal':self.vsa.signal,'composite_man':self.vsa.composite_man,'strength':self.vsa.strength},
            'auction':{'fair_value':self.auction.fair_value,'accepted':self.auction.accepted,
                       'profile_shape':self.auction.profile_shape},
            'order_book_approx':{'bid_ask_imbalance':self.order_book_approx.bid_ask_imbalance,
                                  'dominant_side':self.order_book_approx.dominant_side,
                                  'large_order_detected':self.order_book_approx.large_order_detected,
                                  'iceberg_probability':self.order_book_approx.iceberg_probability,
                                  'market_depth_score':self.order_book_approx.market_depth_score,
                                  'stop_cluster_above':self.order_book_approx.stop_cluster_above,
                                  'stop_cluster_below':self.order_book_approx.stop_cluster_below,
                                  'ob_quality':self.order_book_approx.ob_quality},
            'heatmap':{'heatmap_direction':self.heatmap.heatmap_direction,
                       'peak_activity_price':self.heatmap.peak_activity_price,
                       'thermal_asymmetry':self.heatmap.thermal_asymmetry,
                       'magnet_zone_hi':self.heatmap.magnet_zone_hi,
                       'magnet_zone_lo':self.heatmap.magnet_zone_lo,
                       'hot_zones_count':len(self.heatmap.hot_zones)},
            'inst_footprint':{'absorption_detected':self.inst_footprint.absorption_detected,
                               'exhaustion_detected':self.inst_footprint.exhaustion_detected,
                               'smart_money_direction':self.inst_footprint.smart_money_direction,
                               'lifecycle_stage':self.inst_footprint.lifecycle_stage,
                               'footprint_confidence':self.inst_footprint.footprint_confidence},
            'liq_lifecycle':{'stage':self.liq_lifecycle.stage,'direction':self.liq_lifecycle.direction,
                              'completion_pct':self.liq_lifecycle.completion_pct,
                              'confidence':self.liq_lifecycle.confidence,
                              'expected_move_pips':self.liq_lifecycle.expected_move_pips},
            'volatility_regime':{'regime':self.volatility_regime.regime,
                                  'vol_ratio':self.volatility_regime.vol_ratio,
                                  'percentile':self.volatility_regime.percentile,
                                  'persistence':self.volatility_regime.persistence,
                                  'garch_vol':self.volatility_regime.estimated_garch_vol},
            'equilibrium':self.equilibrium,'ote_zone_hi':self.ote_zone_hi,'ote_zone_lo':self.ote_zone_lo,
        }


# ==============================================================================
# SECTION 3+: ENGINES — see inline code below (compact merged version)
# ==============================================================================
# All engines from v10, v11, liquidity_advanced v5 are merged above in Sections 3-25
# Additional aliases for backward compatibility with STRUCTURE_ENGINE.py

def get_liquidity_score(df, lookback=DEFAULT_LOOKBACK):
    return _engine(lookback).liquidity_score(normalize_df(df))

def get_accumulation_distribution(df, lookback=DEFAULT_LOOKBACK):
    return _engine(lookback).detect_accumulation_distribution(normalize_df(df))

def get_equal_highs_lows(df, lookback=DEFAULT_LOOKBACK):
    return _engine(lookback).detect_equal_highs_lows(normalize_df(df))

def get_manipulation(df, lookback=DEFAULT_LOOKBACK):
    return _engine(lookback).detect_manipulation(normalize_df(df))

def get_session_highs_lows(df, lookback=DEFAULT_LOOKBACK):
    return _engine(lookback).detect_session_highs_lows(normalize_df(df))

def get_kill_zone(df, lookback=DEFAULT_LOOKBACK):
    return _engine(lookback).detect_kill_zone_activity(normalize_df(df))

def get_fibonacci(df, lookback=DEFAULT_LOOKBACK):
    return _engine(lookback).compute_fibonacci_levels(normalize_df(df))

# Quick-access scanner for real-time use
class LiquidityScanner:
    SYMBOLS = ["XAUUSDm","BTCUSDm","USTECHm","US30m","EURUSDm","GBPUSDm","USDJPYm",
               "Volatility 75 Index","Volatility 90 Index"]
    def __init__(self, lookback=DEFAULT_LOOKBACK):
        self._engine = LiquidityEngine(lookback=lookback)
        self._cache: Dict[str, Dict] = {}
        self._lock = threading.Lock()
    def scan_symbol(self, symbol, df):
        snap = self._engine.get_snapshot(df, symbol=symbol)
        snap["symbol"] = symbol
        with self._lock: self._cache[symbol] = snap
        return snap
    def get_cached(self, symbol): return self._cache.get(symbol)
    def scan_all(self, data):
        import threading as th
        results = {}; lock = th.Lock()
        def _run(sym):
            df = data.get(sym)
            if df is None or len(df) < MIN_BARS: return
            s = self.scan_symbol(sym, df)
            with lock: results[sym] = s
        threads = [th.Thread(target=_run, args=(s,), daemon=True) for s in self.SYMBOLS if s in data]
        for t in threads: t.start()
        for t in threads: t.join(timeout=60)
        return results

# ==============================================================================
# SECTION 3: VWAP ENGINE
# ==============================================================================

class VWAPEngine:
    def compute(self, df, session_reset=True, anchor_bar=0):
        result = VWAPResult()
        if not _ok(df, 10): return result
        try:
            d = df.copy()
            tp = (d["high"] + d["low"] + d["close"]) / 3.0
            v = d["tick_volume"].astype(float)
            if v.sum() <= 0: v = pd.Series(np.ones(len(d)), index=d.index)
            if session_reset and "time" in d.columns:
                try:
                    d["_date"] = pd.to_datetime(d["time"]).dt.date
                    today = d["_date"].iloc[-1]; d_today = d[d["_date"] == today]
                    if len(d_today) >= 5:
                        tp = (d_today["high"] + d_today["low"] + d_today["close"]) / 3.0
                        v = d_today["tick_volume"].astype(float)
                        if v.sum() <= 0: v = pd.Series(np.ones(len(d_today)), index=d_today.index)
                except: pass
            cum_v = v.cumsum(); cum_tp = (tp * v).cumsum(); vwap_s = cum_tp / (cum_v + EPS)
            vwap_v = float(vwap_s.iloc[-1])
            var_s = np.cumsum(v.values * (tp.values - vwap_s.values) ** 2)
            std = float(np.sqrt(var_s[-1] / (cum_v.values[-1] + EPS)))
            cp = float(df["close"].iloc[-1]); sd_pos = _div(cp - vwap_v, std + EPS)
            result.vwap = round(vwap_v, 8); result.std = round(std, 8)
            result.upper_1sd = round(vwap_v + std, 8); result.upper_2sd = round(vwap_v + 2*std, 8); result.upper_3sd = round(vwap_v + 3*std, 8)
            result.lower_1sd = round(vwap_v - std, 8); result.lower_2sd = round(vwap_v - 2*std, 8); result.lower_3sd = round(vwap_v - 3*std, 8)
            result.price_vs_vwap = "ABOVE" if cp > vwap_v else "BELOW"; result.sd_position = round(sd_pos, 3); result.mean_reverting = abs(sd_pos) >= 1.8
            a = abs(sd_pos); result.deviation_level = ("EXTREME" if a >= 2.5 else "HIGH" if a >= 1.8 else "ELEVATED" if a >= 1.0 else "NORMAL")
            if len(df) >= 20:
                sh, sl = _find_swings(df, 5, 5)
                if sh:
                    sub = df.iloc[sh[-1]:]
                    if len(sub) >= 3:
                        tp_a = (sub["high"] + sub["low"] + sub["close"]) / 3; v_a = sub["tick_volume"].astype(float)
                        if v_a.sum() > 0: result.anchored_vwap = round(float((tp_a * v_a).cumsum().iloc[-1] / (v_a.cumsum().iloc[-1] + EPS)), 8)
            if len(df) >= 2:
                prev = float(df["close"].iloc[-2])
                if prev > 0: result.price_change_pct = round((cp - prev) / prev * 100, 4)
        except Exception as e: logger.debug("VWAP: %s", e)
        return result

VWAP_ENGINE = VWAPEngine()

# ==============================================================================
# SECTION 4: VOLUME PROFILE ENGINE
# ==============================================================================

class VolumeProfileEngine:
    def compute(self, df, lookback=DEFAULT_LOOKBACK, bins=VP_BINS, va_pct=0.70):
        result = VolumeProfileResult()
        if not _ok(df, lookback + 2): return result
        try:
            w = df.iloc[-lookback:].copy(); hi = float(w["high"].max()); lo = float(w["low"].min())
            if hi <= lo: return result
            tp = ((w["high"] + w["low"] + w["close"]) / 3).values.astype(float); vl = w["tick_volume"].values.astype(float)
            if vl.sum() <= 0: vl = np.ones(len(w))
            hist, edges = np.histogram(tp, bins=bins, range=(lo, hi), weights=vl); tot = hist.sum()
            if tot <= 0: return result
            poc_i = int(np.argmax(hist)); poc_p = float((edges[poc_i] + edges[poc_i + 1]) / 2)
            result.poc = round(poc_p, 8); result.poc_strength = round(float(hist[poc_i] / tot), 4)
            target = tot * va_pct; cum = 0.0; va = [poc_i]; lo_i, hi_i = poc_i - 1, poc_i + 1
            while cum < target:
                cum = sum(hist[i] for i in va)
                if cum >= target: break
                cl = hist[lo_i] if lo_i >= 0 else 0; cr = hist[hi_i] if hi_i < bins else 0
                if cl >= cr and lo_i >= 0: va.append(lo_i); lo_i -= 1
                elif hi_i < bins and cr > 0: va.append(hi_i); hi_i += 1
                else: break
            va_s = sorted(va); result.val = round(float(edges[va_s[0]]), 8); result.vah = round(float(edges[min(va_s[-1] + 1, bins)]), 8)
            result.value_area_width = round(result.vah - result.val, 8)
            mean_v = hist.mean(); std_v = hist.std()
            result.hvn = [{"price_mid": round(float((edges[i]+edges[i+1])/2), 8), "price_lo": round(float(edges[i]), 8), "price_hi": round(float(edges[i+1]), 8), "volume": float(hist[i]), "strength": round(float(hist[i]/tot), 4)} for i in range(len(hist)) if hist[i] > mean_v + std_v * 0.8]
            result.lvn = [{"price_mid": round(float((edges[i]+edges[i+1])/2), 8), "price_lo": round(float(edges[i]), 8), "price_hi": round(float(edges[i+1]), 8), "volume": float(hist[i]), "gap_score": round(float(1.0 - hist[i] / (mean_v + EPS)), 3)} for i in range(len(hist)) if hist[i] < mean_v * 0.35]
            top6 = np.argsort(hist)[-6:][::-1]
            result.top_zones = [{"price_mid": round(float((edges[i]+edges[i+1])/2), 8), "price_lo": round(float(edges[i]), 8), "price_hi": round(float(edges[i+1]), 8), "volume": float(hist[i]), "pct": round(float(hist[i]/tot*100), 2)} for i in top6]
            result.single_prints = [z for z in result.lvn if z["gap_score"] >= 0.85]
            mid = lookback // 2
            he, _ = np.histogram(tp[:mid], bins=bins, range=(lo, hi), weights=vl[:mid]); hl2, _ = np.histogram(tp[mid:], bins=bins, range=(lo, hi), weights=vl[mid:])
            poc_e = int(np.argmax(he)) if he.sum() > 0 else poc_i; poc_l = int(np.argmax(hl2)) if hl2.sum() > 0 else poc_i
            if poc_l > poc_e + 2: result.vpoc_migrating = True; result.vpoc_direction = "UP"
            elif poc_l < poc_e - 2: result.vpoc_migrating = True; result.vpoc_direction = "DOWN"
            else: result.vpoc_migrating = False; result.vpoc_direction = "FLAT"
            above_poc = sum(hist[i] for i in range(poc_i + 1, bins)); below_poc = sum(hist[i] for i in range(poc_i))
            above_pct = above_poc / (tot + EPS); below_pct = below_poc / (tot + EPS)
            if above_pct > 0.60: result.profile_shape = "b-shape"
            elif below_pct > 0.60: result.profile_shape = "P-shape"
            elif result.poc_strength > 0.15 and result.value_area_width / (hi - lo + EPS) > 0.60: result.profile_shape = "D-shape"
            else: result.profile_shape = "Elongated"
            result.balanced = abs(above_pct - below_pct) < 0.20
        except Exception as e: logger.debug("VP: %s", e)
        return result

VP_ENGINE = VolumeProfileEngine()

# ==============================================================================
# SECTION 5: CVD ENGINE
# ==============================================================================

class CVDEngine:
    def compute(self, df, lookback=DEFAULT_LOOKBACK):
        result = CVDResult()
        if not _ok(df, 20): return result
        try:
            w = df.iloc[-lookback:].copy()
            h = w["high"].values.astype(float); l = w["low"].values.astype(float)
            c = w["close"].values.astype(float); vv = w["tick_volume"].values.astype(float)
            rng = h - l + EPS; buy_frac = (c - l) / rng; sell_frac = (h - c) / rng
            delta = (buy_frac - sell_frac) * vv; cvd_s = pd.Series(delta, index=w.index).cumsum()
            cur = float(cvd_s.iloc[-1]); slope = _lr_slope(cvd_s.values[-10:]) if len(cvd_s) >= 10 else 0.0
            trend = "RISING" if slope > 0.5 else "FALLING" if slope < -0.5 else "FLAT"
            pc = float(w["close"].iloc[-1] - w["close"].iloc[-5]) if len(w) >= 5 else 0.0
            cc = float(cvd_s.iloc[-1] - cvd_s.iloc[-5]) if len(cvd_s) >= 5 else 0.0
            divergence = (pc > 0 and cc < -abs(cc) * 0.3) or (pc < 0 and cc > abs(cc) * 0.3)
            hidden_div = pc > 0 and cc > 0 and abs(cc) < abs(pc) * 0.3
            exhaustion = abs(cc) > float(cvd_s.abs().mean()) * 2.0 and abs(pc) / (float(w["close"].mean()) + EPS) < 0.001
            result.current = round(cur, 2); result.trend = trend; result.divergence = divergence
            result.hidden_div = hidden_div; result.exhaustion = exhaustion
            result.series_20 = cvd_s.values.tolist()[-20:]; result.slope = round(slope, 4); result.delta_per_bar = round(float(delta.mean()), 2)
            if len(cvd_s) >= 10:
                cvd_std = float(cvd_s.rolling(20, min_periods=5).std().iloc[-1])
                result.strength = _clip(abs(cur) / (cvd_std * 2 + EPS))
        except Exception as e: logger.debug("CVD: %s", e)
        return result

CVD_ENGINE = CVDEngine()

# ==============================================================================
# SECTION 6: ORDER BOOK APPROXIMATION ENGINE
# ==============================================================================

class OrderBookApproxEngine:
    """Approximates order book from OHLCV. No real DOM needed."""
    def compute(self, df, symbol="XAUUSD", lookback=DEFAULT_LOOKBACK):
        result = OrderBookApprox()
        if not _ok(df, 20): return result
        try:
            atr = _atr(df); cp = float(df["close"].iloc[-1]); w = df.iloc[-lookback:]
            h_arr = w["high"].values.astype(float); l_arr = w["low"].values.astype(float)
            c_arr = w["close"].values.astype(float); o_arr = w["open"].values.astype(float)
            v_arr = w["tick_volume"].values.astype(float); avg_v = float(v_arr.mean())
            rng_arr = h_arr - l_arr + EPS; close_pos = (c_arr - l_arr) / rng_arr
            recent_n = min(10, len(w)); cp_r = close_pos[-recent_n:]; v_r = v_arr[-recent_n:]
            w_avg_pos = float(np.average(cp_r, weights=v_r + EPS)); imbalance = (w_avg_pos - 0.5) * 2.0
            result.bid_ask_imbalance = round(imbalance, 3)
            result.dominant_side = "BUY" if imbalance > 0.25 else "SELL" if imbalance < -0.25 else "NEUTRAL"
            vol_ratios = v_arr / (avg_v + EPS)
            for i in range(-10, 0):
                if vol_ratios[i] > 2.5:
                    move = abs(c_arr[i] - o_arr[i]) / (atr + EPS)
                    if move < 0.4:
                        result.large_order_detected = True
                        result.large_order_side = "BUY" if close_pos[i] > 0.6 else "SELL" if close_pos[i] < 0.4 else "NEUTRAL"
                        result.large_order_price = round(float((h_arr[i] + l_arr[i]) / 2), 8); break
            sh, sl = _find_swings(w, 3, 3)
            if sh:
                ha = [float(w.iloc[i]["high"]) for i in sh[-5:] if float(w.iloc[i]["high"]) > cp]
                if ha: result.stop_cluster_above = round(min(ha), 8)
            if sl:
                la = [float(w.iloc[i]["low"]) for i in sl[-5:] if float(w.iloc[i]["low"]) < cp]
                if la: result.stop_cluster_below = round(max(la), 8)
            ps = _pip_size(symbol); mag = 10 ** max(0, -int(math.floor(math.log10(ps + EPS))) - 1); cp_round = round(cp / mag) * mag
            if result.stop_cluster_above == 0.0: result.stop_cluster_above = round(cp_round + mag * 10, 8)
            if result.stop_cluster_below == 0.0: result.stop_cluster_below = round(cp_round - mag * 10, 8)
            vp_hist, vp_edges = np.histogram(c_arr, bins=OB_BINS, weights=v_arr)
            if vp_hist.sum() > 0:
                vp_mean = vp_hist.mean(); vp_std = vp_hist.std()
                for i in range(OB_BINS):
                    mid = float((vp_edges[i] + vp_edges[i + 1]) / 2)
                    if vp_hist[i] > vp_mean + vp_std * 1.5:
                        if mid > cp and result.estimated_ask_wall == 0.0: result.estimated_ask_wall = round(mid, 8)
                        elif mid < cp and result.estimated_bid_wall == 0.0: result.estimated_bid_wall = round(mid, 8)
            bvol = float(np.sum(close_pos[-20:] * v_arr[-20:])); svol = float(np.sum((1 - close_pos[-20:]) * v_arr[-20:]))
            result.absorbed_buy_volume = round(bvol, 2); result.absorbed_sell_volume = round(svol, 2)
            rv = float(v_arr[-3:].mean()); rr = float(rng_arr[-3:].mean()); hv = float(v_arr[:-3].mean()) if len(v_arr) > 3 else avg_v; hr = float(rng_arr[:-3].mean()) if len(rng_arr) > 3 else 1.0
            ve = rv / (hv + EPS); rr2 = rr / (hr + EPS)
            result.iceberg_probability = round(min(1.0, (ve - 2.0) * 0.3 + 0.5) if ve > 2.0 and rr2 < 0.6 else 0.0, 3)
            lv = float(v_arr[-1]) / (avg_v + EPS); lr = rng_arr[-1]; lb = abs(c_arr[-1] - o_arr[-1]); wick_r = (lr - lb) / (lr + EPS)
            result.spoofing_probability = round(min(1.0, (lv - 2.5) * 0.2 + 0.4) if lv > 2.5 and wick_r > 0.7 else 0.0, 3)
            result.market_depth_score = round(1.0 - min(1.0, float(v_arr.std()) / (avg_v + EPS)), 3)
            result.ob_quality = "DEEP" if result.market_depth_score > 0.7 else "NORMAL" if result.market_depth_score > 0.4 else "THIN"
            result.liquidity_imbalance_pct = round(abs(bvol - svol) / (bvol + svol + EPS) * 100, 1)
            result.estimated_spread_pips = round(float(rng_arr[-5:].mean()) * 0.05 / (_pip_size(symbol) + EPS), 1)
        except Exception as e: logger.debug("OBApprox: %s", e)
        return result

OB_APPROX_ENGINE = OrderBookApproxEngine()

# ==============================================================================
# SECTION 7: HEATMAP ENGINE
# ==============================================================================

class HeatmapEngine:
    def compute(self, df, lookback=DEFAULT_LOOKBACK, bins=HEATMAP_BINS):
        result = HeatmapResult()
        if not _ok(df, lookback + 2): return result
        try:
            w = df.iloc[-lookback:].copy(); hi = float(w["high"].max()); lo = float(w["low"].min())
            if hi <= lo: return result
            atr = _atr(df); cp = float(df["close"].iloc[-1]); edges = np.linspace(lo, hi, bins + 1); bin_size = (hi - lo) / bins
            vol_score = np.zeros(bins); touch_score = np.zeros(bins); rev_score = np.zeros(bins); tw = np.linspace(0.3, 1.0, len(w))
            h_arr = w["high"].values.astype(float); l_arr = w["low"].values.astype(float); c_arr = w["close"].values.astype(float); o_arr = w["open"].values.astype(float); v_arr = w["tick_volume"].values.astype(float)
            for bi in range(len(w)):
                t = tw[bi]; bh = h_arr[bi]; bl = l_arr[bi]; bv = v_arr[bi]; sb = max(0, int((bl - lo) / bin_size)); eb = min(bins - 1, int((bh - lo) / bin_size)); nb = eb - sb + 1
                for b in range(sb, eb + 1): vol_score[b] += bv * t / nb; touch_score[b] += t * 0.1
                br = bh - bl + EPS; bb = abs(c_arr[bi] - o_arr[bi]); bw = br - bb
                if bw > bb * 1.5:
                    if c_arr[bi] > o_arr[bi]: rev_score[max(0, int((bl - lo) / bin_size))] += t * 2.0
                    else: rev_score[min(bins - 1, int((bh - lo) / bin_size))] += t * 2.0
            mv = vol_score.max() + EPS; mt = touch_score.max() + EPS; mr = rev_score.max() + EPS
            thermal = vol_score / mv * 0.50 + touch_score / mt * 0.25 + rev_score / mr * 0.25
            result.thermal_grid = [{"bin_idx": i, "price_lo": round(float(edges[i]), 8), "price_hi": round(float(edges[i+1]), 8), "price_mid": round(float((edges[i]+edges[i+1])/2), 8), "thermal": round(float(thermal[i]), 4)} for i in range(bins)]
            tm = thermal.mean(); ts = thermal.std()
            result.hot_zones = [{"price_lo": round(float(edges[i]), 8), "price_hi": round(float(edges[i+1]), 8), "price_mid": round(float((edges[i]+edges[i+1])/2), 8), "heat": round(float(thermal[i]), 4)} for i in range(bins) if thermal[i] > tm + ts * 0.8]
            result.cold_zones = [{"price_lo": round(float(edges[i]), 8), "price_hi": round(float(edges[i+1]), 8), "price_mid": round(float((edges[i]+edges[i+1])/2), 8), "heat": round(float(thermal[i]), 4)} for i in range(bins) if thermal[i] < tm * 0.35]
            pb = int(np.argmax(thermal)); cb = int(np.argmin(thermal))
            result.peak_activity_price = round(float((edges[pb] + edges[pb+1]) / 2), 8); result.lowest_activity_price = round(float((edges[cb] + edges[cb+1]) / 2), 8)
            bm = np.array([(edges[i] + edges[i+1]) / 2 for i in range(bins)]); result.activity_centroid = round(float(np.average(bm, weights=thermal + EPS)), 8)
            cpb = max(0, min(bins - 1, int((cp - lo) / bin_size))); ah = thermal[cpb:].mean() if cpb < bins else 0.0; bh2 = thermal[:cpb].mean() if cpb > 0 else 0.0
            result.thermal_asymmetry = round(float((ah - bh2) / (ah + bh2 + EPS)), 3)
            result.heatmap_direction = "BULL" if result.thermal_asymmetry < -0.15 else "BEAR" if result.thermal_asymmetry > 0.15 else "NEUTRAL"
            ah_z = [z for z in result.hot_zones if z["price_mid"] > cp]; bh_z = [z for z in result.hot_zones if z["price_mid"] < cp]
            result.magnet_zone_hi = round(min(ah_z, key=lambda z: z["price_mid"])["price_mid"], 8) if ah_z else round(hi, 8)
            result.magnet_zone_lo = round(max(bh_z, key=lambda z: z["price_mid"])["price_mid"], 8) if bh_z else round(lo, 8)
        except Exception as e: logger.debug("Heatmap: %s", e)
        return result

HEATMAP_ENGINE = HeatmapEngine()

# ==============================================================================
# SECTION 8: KALMAN FILTER
# ==============================================================================

class KalmanOrderFlowFilter:
    def __init__(self, Q=0.008, R=0.4): self.Q = Q; self.R = R
    def filter_series(self, raw):
        x = 0.0; P = 1.0; result = np.zeros(len(raw))
        for i, z in enumerate(raw): P = P + self.Q; K = P / (P + self.R); x = x + K * (z - x); P = (1.0 - K) * P; result[i] = x
        return result
    def filter_latest(self, raw): fl = self.filter_series(raw); return float(fl[-1]) if len(fl) > 0 else 0.0

KALMAN_FILTER = KalmanOrderFlowFilter()

# ==============================================================================
# SECTION 9: ADAPTIVE VOLATILITY REGIME ENGINE
# ==============================================================================

class AdaptiveVolatilityEngine:
    def compute(self, df, lookback=DEFAULT_LOOKBACK):
        result = VolatilityRegimeResult()
        if not _ok(df, lookback + ATR_PERIOD): return result
        try:
            atr_s = _atr_series(df, ATR_PERIOD).dropna()
            if atr_s.empty: return result
            cur_atr = float(atr_s.iloc[-1]); hist_atr = float(atr_s.rolling(lookback, min_periods=lookback // 2).mean().iloc[-1])
            result.current_vol = round(cur_atr, 8); result.historical_vol = round(hist_atr, 8); result.vol_ratio = round(_div(cur_atr, hist_atr, 1.0), 3)
            result.percentile = round(_percentile_rank(atr_s.iloc[:-1], cur_atr), 1)
            atr_slope = _lr_slope(atr_s.values[-10:]) if len(atr_s) >= 10 else 0.0
            result.vol_trend = "RISING" if atr_slope > 0.001 else "FALLING" if atr_slope < -0.001 else "FLAT"
            returns = df["close"].pct_change().dropna().values[-lookback:]
            if len(returns) >= 20:
                omega = float(np.var(returns) * 0.05); alpha = 0.10; beta = 0.85; sigma2 = float(np.var(returns[:20]))
                for r in returns[20:]: sigma2 = omega + alpha * r ** 2 + beta * sigma2
                result.estimated_garch_vol = round(float(np.sqrt(max(0, sigma2))), 8); result.persistence = round(alpha + beta, 4)
            else: result.estimated_garch_vol = cur_atr; result.persistence = 0.95
            pct = result.percentile
            result.regime = ("DEAD_MARKET" if pct < 10 else "COMPRESSION" if pct < 25 else "NORMAL" if pct < 70 else "EXPANSION" if pct < 85 else "NEWS_SPIKE" if pct < 95 else "HYPER_VOLATILE")
            q10 = float(atr_s.quantile(0.10)); q25 = float(atr_s.quantile(0.25)); q70 = float(atr_s.quantile(0.70)); q85 = float(atr_s.quantile(0.85)); q95 = float(atr_s.quantile(0.95)); qmax = float(atr_s.max() + 1)
            bounds = {"DEAD_MARKET": (0, q10), "COMPRESSION": (q10, q25), "NORMAL": (q25, q70), "EXPANSION": (q70, q85), "NEWS_SPIKE": (q85, q95), "HYPER_VOLATILE": (q95, qmax)}
            lo_b, hi_b = bounds.get(result.regime, (0, qmax)); rb = 0
            for val in reversed(atr_s.values):
                if lo_b <= val < hi_b: rb += 1
                else: break
            result.regime_bars = rb
            result.next_regime_prob = {"STAY": round(result.persistence * 0.8, 3), "UP": round((1 - result.persistence) * (0.5 + atr_slope * 10), 3), "DOWN": round((1 - result.persistence) * (0.5 - atr_slope * 10), 3)}
        except Exception as e: logger.debug("AdaptiveVol: %s", e)
        return result

ADAPTIVE_VOL_ENGINE = AdaptiveVolatilityEngine()


class SweepDetectionEngine:
    def detect(self,df,pools=None,atr=0.0,lookback=DEFAULT_LOOKBACK):
        result=SweepResult()
        if not _ok(df,20): return result
        if atr<=0: atr=_atr(df)
        try:
            w=df.iloc[-lookback:].reset_index(drop=True); eps=atr*0.12
            hh=float(df.iloc[-lookback:-5]["high"].max()) if lookback>5 else float(w["high"].max())
            hl=float(df.iloc[-lookback:-5]["low"].min()) if lookback>5 else float(w["low"].min())
            rec=df.iloc[-10:]; rh=float(rec["high"].max()); rl=float(rec["low"].min()); rc=float(rec["close"].iloc[-1])
            if rl<hl-eps and rc>hl:
                vc=False
                if "tick_volume" in rec.columns:
                    av=float(df["tick_volume"].rolling(20).mean().iloc[-1]); vc=float(rec["tick_volume"].max())>av*1.3
                disp=abs(float(rec["close"].iloc[-1])-float(rec["close"].iloc[0]))>atr*0.5
                rev=float(rec["close"].iloc[-1])>float(rec["close"].iloc[-3]) if len(rec)>=3 else False
                return SweepResult(occurred=True,direction="DOWN",sweep_type="EXTERNAL_SWEEP",strength=min(1.0,0.60+(0.15 if vc else 0)+(0.15 if disp else 0)),volume_confirm=vc,reversal_started=rev,displacement=disp,swept_level=hl,rejection_pips=round(abs(rc-rl)/(atr+EPS)*10,1),reversal_signal="BUY" if rev else "NONE")
            if rh>hh+eps and rc<hh:
                vc=False
                if "tick_volume" in rec.columns:
                    av=float(df["tick_volume"].rolling(20).mean().iloc[-1]); vc=float(rec["tick_volume"].max())>av*1.3
                disp=abs(float(rec["close"].iloc[-1])-float(rec["close"].iloc[0]))>atr*0.5
                rev=float(rec["close"].iloc[-1])<float(rec["close"].iloc[-3]) if len(rec)>=3 else False
                return SweepResult(occurred=True,direction="UP",sweep_type="EXTERNAL_SWEEP",strength=min(1.0,0.60+(0.15 if vc else 0)+(0.15 if disp else 0)),volume_confirm=vc,reversal_started=rev,displacement=disp,swept_level=hh,rejection_pips=round(abs(rh-rc)/(atr+EPS)*10,1),reversal_signal="SELL" if rev else "NONE")
            if len(df)>=5:
                b2=df.iloc[-3]; b1=df.iloc[-2]; bn=df.iloc[-1]
                if float(b1["close"])>float(b2["high"]) and float(bn["close"])<float(b2["high"])-eps:
                    return SweepResult(occurred=True,direction="UP",sweep_type="TURTLE_SOUP",strength=0.80,volume_confirm=False,reversal_started=True,displacement=True,swept_level=float(b2["high"]),reversal_signal="SELL")
                if float(b1["close"])<float(b2["low"]) and float(bn["close"])>float(b2["low"])+eps:
                    return SweepResult(occurred=True,direction="DOWN",sweep_type="TURTLE_SOUP",strength=0.80,volume_confirm=False,reversal_started=True,displacement=True,swept_level=float(b2["low"]),reversal_signal="BUY")
        except Exception as e: logger.debug("SW:%s",e)
        return result
    def detect_stop_runs(self,df,atr=0.0):
        res={"bull_run":False,"bear_run":False,"run_strength":0.0,"run_direction":"NONE","volume_spike":False}
        if not _ok(df,10): return res
        if atr<=0: atr=_atr(df)
        try:
            l3=df.iloc[-3:]; prev=df.iloc[-10:-3]
            mh=float(l3["high"].max()); ml=float(l3["low"].min()); cl=float(df["close"].iloc[-1])
            ph=float(prev["high"].max()); pl=float(prev["low"].min()); vs=False
            if "tick_volume" in df.columns:
                av=float(df["tick_volume"].rolling(20,min_periods=5).mean().iloc[-1]); cv=float(df["tick_volume"].iloc[-1]); vs=cv>av*1.8
            res["volume_spike"]=vs
            if ml<pl-atr*0.05 and cl>pl: res.update({"bull_run":True,"run_direction":"BUY","run_strength":min(1.0,0.6+(0.2 if vs else 0))})
            elif mh>ph+atr*0.05 and cl<ph: res.update({"bear_run":True,"run_direction":"SELL","run_strength":min(1.0,0.6+(0.2 if vs else 0))})
        except Exception as e: logger.debug("SR:%s",e)
        return res


# Core engine instantiations

class OrderFlowEngine2:
    def analyze(self, df, lookback=DEFAULT_LOOKBACK):
        result = OrderFlowResult()
        if not _ok(df,20): return result
        try:
            w=df.iloc[-lookback:].copy(); atr=_atr(df); cp=float(df['close'].iloc[-1])
            v=w['tick_volume'].values.astype(float); c=w['close'].values.astype(float)
            o=w['open'].values.astype(float); h=w['high'].values.astype(float); l=w['low'].values.astype(float)
            avg_v=float(np.mean(v)) if len(v)>0 else 1.0; last_v=v[-1] if len(v)>0 else 0
            rng=h-l+EPS; bvol=((c-l)/rng)*v; svol=((h-c)/rng)*v; tot=bvol.sum()+svol.sum()
            if tot>0:
                result.buy_pct=round(float(bvol.sum()/tot*100),1); result.sell_pct=round(float(svol.sum()/tot*100),1)
                p=(bvol.sum()-svol.sum())/tot; result.pressure=round(float(p),3); result.raw_pressure=result.pressure
                result.dominant_side='BUY' if p>0.20 else 'SELL' if p<-0.20 else 'NEUTRAL'
            raw_p=(bvol-svol)/(bvol+svol+EPS)
            result.kalman_pressure=round(KALMAN_FILTER.filter_latest(raw_p),4)
            rr=abs(float(df['close'].iloc[-1])-float(df['close'].iloc[-5])) if len(df)>=5 else 0
            rv=float(df['tick_volume'].iloc[-5:].mean()) if len(df)>=5 else avg_v
            result.absorption=(rv>avg_v*1.5 and rr<atr*0.25)
            if len(df)>=10:
                pv10=abs(cp-float(df['close'].iloc[-10]))/(atr+EPS)
                vv10=float(df['tick_volume'].iloc[-3:].mean())/(float(df['tick_volume'].iloc[-10:-3].mean())+EPS)
                result.exhaustion=pv10>2.0 and vv10<0.7
            lb=df.iloc[-1]; br=float(lb['high'])-float(lb['low']); bb=abs(float(lb['close'])-float(lb['open']))
            result.displacement=bb>atr*0.6 and last_v>avg_v*1.3 and br>0 and bb/br>0.6
            result.shift_detected=result.absorption or result.exhaustion
            result.shift_direction=result.dominant_side if result.shift_detected else 'NONE'
            result.large_order_est=last_v>avg_v*3.0
            h2=datetime.now(timezone.utc).hour
            result.dark_pool_signal=result.absorption and h2 in (7,8,13,14,22,23) and last_v>avg_v*2.0
            result.confidence=round(sum([result.absorption,result.exhaustion,result.displacement,result.large_order_est,result.dark_pool_signal])/5,3)
        except Exception as e: logger.debug("OF2:%s",e)
        return result

OF_ENGINE = OrderFlowEngine2()
SWEEP_ENGINE = SweepDetectionEngine()

class LiqPoolEngine2:
    def map_pools(self,df,symbol="XAUUSD",lookback=DEFAULT_LOOKBACK,atr_mult=0.20):
        result={'bsl':[],'ssl':[],'eqh':[],'eql':[],'round':[]}
        if not _ok(df,lookback): return result
        try:
            w=df.iloc[-lookback:].reset_index(drop=True); atr=_atr(df); tol=atr*atr_mult; cp=float(df['close'].iloc[-1])
            sh,sl=_find_swings(w,left=4,right=4)
            for i in sh[-10:]:
                sp=float(w.iloc[i]['high']); tc=sum(1 for j in range(i+1,len(w)) if abs(float(w.iloc[j]['high'])-sp)<=tol)
                sw2=any(float(w.iloc[j]['close'])>sp for j in range(i+1,len(w)))
                result['bsl'].append(LiquidityPool(pool_type='BSL',price=round(sp,8),strength=min(1.0,0.55+tc*0.12),touches=tc,is_swept=sw2,distance_atr=round(_div(abs(cp-sp),atr),2)))
            for i in sl[-10:]:
                sp=float(w.iloc[i]['low']); tc=sum(1 for j in range(i+1,len(w)) if abs(float(w.iloc[j]['low'])-sp)<=tol)
                sw2=any(float(w.iloc[j]['close'])<sp for j in range(i+1,len(w)))
                result['ssl'].append(LiquidityPool(pool_type='SSL',price=round(sp,8),strength=min(1.0,0.55+tc*0.12),touches=tc,is_swept=sw2,distance_atr=round(_div(abs(cp-sp),atr),2)))
            highs=[(i,float(w.iloc[i]['high'])) for i in sh]
            for i in range(len(highs)):
                for j in range(i+1,len(highs)):
                    if abs(highs[i][1]-highs[j][1])<=tol:
                        mp=(highs[i][1]+highs[j][1])/2
                        result['eqh'].append(LiquidityPool(pool_type='EQH',price=round(mp,8),strength=0.88,touches=2,equal_levels=True,distance_atr=round(_div(abs(cp-mp),atr),2)))
            lows=[(i,float(w.iloc[i]['low'])) for i in sl]
            for i in range(len(lows)):
                for j in range(i+1,len(lows)):
                    if abs(lows[i][1]-lows[j][1])<=tol:
                        mp=(lows[i][1]+lows[j][1])/2
                        result['eql'].append(LiquidityPool(pool_type='EQL',price=round(mp,8),strength=0.88,touches=2,equal_levels=True,distance_atr=round(_div(abs(cp-mp),atr),2)))
            ps=_pip_size(symbol); mg=10**max(0,-int(math.floor(math.log10(ps+EPS)))-1)
            cpr=round(cp/mg)*mg
            for off in [-3,-2,-1,0,1,2,3]:
                rn=round(cpr+off*mg*10,8)
                if abs(rn-cp)>atr*0.5: result['round'].append(LiquidityPool(pool_type='ROUND',price=rn,strength=0.65,touches=0,distance_atr=round(_div(abs(cp-rn),atr),2)))
            for k in result: result[k].sort(key=lambda p:abs(p.price-cp))
        except Exception as e: logger.debug("LP2:%s",e)
        return result
    def identify_run_targets(self,pools,cp,sweep,ms,atr):
        ta=tb=0.0; pb=pe=0.30
        try:
            for p in pools.get('bsl',[]):
                if not p.is_swept and p.price>cp: ta=p.price; break
            if not ta:
                for p in pools.get('eqh',[]):
                    if not p.is_swept and p.price>cp: ta=p.price; break
            for p in pools.get('ssl',[]):
                if not p.is_swept and p.price<cp: tb=p.price; break
            if not tb:
                for p in pools.get('eql',[]):
                    if not p.is_swept and p.price<cp: tb=p.price; break
            mss=ms.get('mss'); st=ms.get('current_structure','RANGING')
            if sweep.occurred:
                if sweep.direction=='DOWN' and sweep.reversal_started: pb=0.72+sweep.strength*0.15; pe=0.28
                elif sweep.direction=='UP' and sweep.reversal_started: pe=0.72+sweep.strength*0.15; pb=0.28
            if mss=='BUY': pb=min(0.92,pb+0.15)
            elif mss=='SELL': pe=min(0.92,pe+0.15)
            if st=='UPTREND': pb=min(0.88,pb+0.10)
            elif st=='DOWNTREND': pe=min(0.88,pe+0.10)
            pb=_clip(pb,0.05,0.95); pe=_clip(pe,0.05,0.95)
        except Exception as e: logger.debug("RT2:%s",e)
        return round(ta,8),round(tb,8),round(pb,3),round(pe,3)

LIQ_POOL_ENGINE = LiqPoolEngine2()

# ==============================================================================
# SECTIONS 16-27: REMAINING ENGINES (COMPACT FORM)
# ==============================================================================

EPS2 = 1e-10

class _VSA:
    def analyze(self, df, atr=0.0):
        r = VSAResult()
        if not _ok(df,20): return r
        if atr<=0: atr=_atr(df)
        try:
            last=df.iloc[-1]; v=df['tick_volume']; va=float(v.rolling(20,min_periods=10).mean().iloc[-1])
            vc=float(last['tick_volume']); vr=_div(vc,va)
            sp=float(last['high']-last['low']); bd=abs(float(last['close'])-float(last['open']))
            cl=float(last['close']); hi=float(last['high']); lo=float(last['low'])
            cp2=_div(cl-lo,hi-lo+EPS)
            r.spread="NARROW" if sp<atr*0.5 else "WIDE" if sp>atr*1.5 else "NORMAL"
            r.volume_type="LOW" if vc<va*0.5 else "ULTRA_HIGH" if vc>va*2.5 else "HIGH" if vc>va*1.5 else "NORMAL"
            pd2='UP' if len(df)>=5 and cl>float(df['close'].iloc[-5]) else 'DOWN' if len(df)>=5 and cl<float(df['close'].iloc[-5]) else 'FLAT'
            if vr>=1.8 and r.spread=="NARROW" and cp2>0.55 and pd2=='DOWN':
                r.signal="STOPPING_VOLUME";r.composite_man="BUYING";r.strength=min(1.0,vr*0.25+0.3)
                r.description="Stopping volume at lows"
            elif vr<0.6 and pd2=='UP':
                r.signal="NO_SUPPLY";r.composite_man="BUYING";r.strength=0.55
                r.description="No supply on up move"
            elif vr>=3.0 and r.spread=="WIDE" and pd2=='UP':
                r.signal="CLIMAX_BUY";r.composite_man="DISTRIBUTING";r.strength=min(1.0,vr*0.2)
                r.description="Buying climax"
            elif vr>=3.0 and r.spread=="WIDE" and pd2=='DOWN':
                r.signal="CLIMAX_SELL";r.composite_man="ACCUMULATING";r.strength=min(1.0,vr*0.2)
                r.description="Selling climax"
            elif r.spread=="WIDE" and cp2<0.35 and pd2=='UP':
                r.signal="UPTHRUST";r.composite_man="SELLING";r.strength=min(1.0,vr*0.3+0.2)
                r.description="Upthrust - institutional selling"
            elif r.spread=="WIDE" and cp2>0.65 and pd2=='DOWN':
                r.signal="SPRING";r.composite_man="BUYING";r.strength=min(1.0,vr*0.3+0.2)
                r.description="Spring - institutional buying"
            elif vr>=1.5 and pd2=='DOWN':
                r.signal="BACKGROUND_SUPPLY";r.composite_man="SELLING";r.strength=min(0.7,vr*0.2)
                r.description="Background supply"
            elif vr>=1.5 and pd2=='UP':
                r.signal="BACKGROUND_DEMAND";r.composite_man="BUYING";r.strength=min(0.7,vr*0.2)
                r.description="Background demand"
            else:
                r.signal="NEUTRAL";r.composite_man="NEUTRAL";r.strength=0.3;r.description="No clear VSA"
            r.effort_result="HIGH_EFFORT_LOW_RESULT" if vr>1.5 and bd/(atr+EPS)<0.4 else "LOW_EFFORT_HIGH_RESULT" if vr<0.5 and bd/(atr+EPS)>0.6 else "BALANCED"
            r.bar_type="REVERSAL_BAR" if cp2>0.7 or cp2<0.3 else "CONTINUATION_BAR"
        except Exception as e: logger.debug("VSA2:%s",e)
        return r

class _AuctionEngine:
    def analyze(self, df, vp, vwap, atr=0.0):
        r=AuctionTheoryResult()
        if not _ok(df,30): return r
        if atr<=0: atr=_atr(df)
        try:
            cp=float(df['close'].iloc[-1]); tol=atr*0.15
            r.fair_value=vp.poc if vp.poc>0 else vwap.vwap
            if vp.val>0 and vp.vah>0:
                r.accepted=vp.val-tol<=cp<=vp.vah+tol
                r.rejected=not r.accepted and len(df)>=3 and (
                    (cp>vp.vah+tol and float(df['close'].iloc[-3])<=vp.vah) or
                    (cp<vp.val-tol and float(df['close'].iloc[-3])>=vp.val))
            r.profile_shape=vp.profile_shape
            if len(df)>=20:
                pr=float(df['high'].iloc[-20:].max()-df['low'].iloc[-20:].min())
                a2=_atr(df.iloc[-20:])
                r.rotational=pr<a2*6; r.trending=pr>a2*10
            if vp.vah>0 and vp.val>0:
                r.initiative_buyers=cp>vp.vah+tol; r.initiative_sellers=cp<vp.val-tol
                if len(df)>=5:
                    r.responsive_buyers=float(df['low'].iloc[-5:].min())<vp.val and cp>vp.val
                    r.responsive_sellers=float(df['high'].iloc[-5:].max())>vp.vah and cp<vp.vah
            r.auction_type="ROTATIONAL" if r.rotational else "TRENDING" if r.trending else "NORMAL"
        except Exception as e: logger.debug("Auction2:%s",e)
        return r

class _MMEngine:
    SB=[(2,5),(10,11),(14,15)]
    def analyze(self,df,sw,ms,vwap,vp,atr=0.0):
        r=MarketMakerCycle()
        if not _ok(df,30): return r
        if atr<=0: atr=_atr(df)
        try:
            cp=float(df['close'].iloc[-1]); h=datetime.now(timezone.utc).hour
            r.silver_bullet=any(s<=h<e for s,e in self.SB)
            c=df['close']; bm=c.rolling(20,min_periods=10).mean(); bs=c.rolling(20,min_periods=10).std()
            bw=float((bm+2*bs-bm+2*bs).iloc[-1])/2; bwa=float((bm+2*bs-bm+2*bs).rolling(40,min_periods=20).mean().iloc[-1]) if len(df)>=40 else bw
            # simplified BB squeeze
            bb_u=bm+2*bs; bb_l=bm-2*bs
            bw2=float((bb_u-bb_l).iloc[-1]); bwa2=float((bb_u-bb_l).rolling(40,min_periods=20).mean().iloc[-1]) if len(df)>=40 else bw2
            sq=bw2<bwa2*0.65
            adx_v=pdi_v=mdi_v=0.0
            if len(df)>=20:
                hv=df['high'];lv=df['low'];pc=c.shift(1)
                tr2=pd.concat([hv-lv,(hv-pc).abs(),(lv-pc).abs()],axis=1).max(axis=1)
                pdm=(hv.diff()).clip(lower=0); mdm=(-lv.diff()).clip(lower=0)
                pdm[pdm<mdm]=0; mdm[mdm<pdm]=0
                as2=tr2.ewm(com=13,adjust=False).mean()
                pdi=100*pdm.ewm(com=13,adjust=False).mean()/(as2+EPS)
                mdi=100*mdm.ewm(com=13,adjust=False).mean()/(as2+EPS)
                dx=100*(pdi-mdi).abs()/(pdi+mdi+EPS)
                adx_v=float(dx.ewm(com=13,adjust=False).mean().iloc[-1])
                pdi_v=float(pdi.iloc[-1]); mdi_v=float(mdi.iloc[-1])
            if sq and adx_v<20: r.phase="CONSOLIDATION";r.direction="NEUTRAL";r.confidence=0.70
            elif sw.occurred and not sw.reversal_started:
                r.phase="EXPANSION";r.manipulation_done=True
                r.direction="BUY" if sw.direction=='DOWN' else "SELL"
                r.confidence=0.65+sw.strength*0.15
            elif sw.occurred and sw.reversal_started:
                sh2,sl2=_find_swings(df,5,5)
                if sh2 and sl2:
                    if sw.direction=='DOWN':
                        slo=float(df.iloc[sl2[-1]]['low']); shi=float(df.iloc[sh2[-1]]['high'])
                        r.ote_zone_lo=round(slo+(shi-slo)*0.618,8); r.ote_zone_hi=round(slo+(shi-slo)*0.786,8)
                        r.direction="BUY"
                    else:
                        shi=float(df.iloc[sh2[-1]]['high']); slo=float(df.iloc[sl2[-1]]['low'])
                        r.ote_zone_hi=round(shi-(shi-slo)*0.618,8); r.ote_zone_lo=round(shi-(shi-slo)*0.786,8)
                        r.direction="SELL"
                ino=r.ote_zone_lo<=cp<=r.ote_zone_hi
                r.phase="RETRACEMENT" if not ino else "CONTINUATION"
                r.displacement_done=True; r.confidence=0.72 if ino else 0.55
            elif adx_v>=30:
                r.phase="CONTINUATION"; r.direction="BUY" if pdi_v>mdi_v else "SELL"
                r.displacement_done=True; r.confidence=min(0.85,adx_v/50)
            else: r.phase="UNKNOWN"; r.confidence=0.30
            if r.silver_bullet: r.confidence=min(1.0,r.confidence+0.08)
            r.retracement_level=float(vwap.vwap) if vwap.vwap>0 else vp.poc
        except Exception as e: logger.debug("MM2:%s",e)
        return r

class _InstFootprint:
    def analyze(self,df,cvd,vsa,vp,vwap,lookback=DEFAULT_LOOKBACK):
        r=InstitutionalFootprint()
        if not _ok(df,20): return r
        try:
            atr=_atr(df); w=df.iloc[-lookback:]
            va=w['tick_volume'].values.astype(float)
            ca=w['close'].values.astype(float); oa=w['open'].values.astype(float)
            ha=w['high'].values.astype(float); la=w['low'].values.astype(float)
            avg_v=float(va.mean()); rng2=ha-la+EPS; cp3=_div(ca-la,rng2)
            rv5=float(va[-5:].mean()); rr5=float(rng2[-5:].mean())
            hv5=float(va[:-5].mean()) if len(va)>5 else avg_v
            hr5=float(rng2[:-5].mean()) if len(rng2)>5 else 1.0
            if rv5>hv5*1.5 and rr5<hr5*0.8:
                r.absorption_detected=True; dc=float(cp3[-5:].mean())
                r.absorption_side='BUY' if dc>0.55 else 'SELL'
                r.absorption_strength=_clip((rv5/(hv5+EPS)-1.0)*0.5)
            if len(df)>=15:
                pm=abs(ca[-1]-ca[-10])/(atr+EPS); vt=_lr_slope(va[-10:])
                if pm>2.5 and vt<-0.3:
                    r.exhaustion_detected=True; r.exhaustion_side='BUY' if ca[-1]>ca[-10] else 'SELL'
                    r.exhaustion_strength=_clip((pm-2.5)*0.3+0.5)
            r.delta_divergence=cvd.divergence
            r.delta_divergence_dir='BULLISH' if cvd.trend=='RISING' and cvd.divergence else 'BEARISH' if cvd.trend=='FALLING' and cvd.divergence else 'NONE'
            z=(va[-1]-avg_v)/(va.std()+EPS); r.volume_anomaly=abs(z)>2.5; r.anomaly_score=round(min(1.0,abs(z)/5.0),3)
            sigs=[]
            if r.absorption_detected: sigs.append(1 if r.absorption_side=='BUY' else -1)
            if r.exhaustion_detected: sigs.append(-1 if r.exhaustion_side=='BUY' else 1)
            if vsa.composite_man in ('BUYING','ACCUMULATING'): sigs.append(1)
            elif vsa.composite_man in ('SELLING','DISTRIBUTING'): sigs.append(-1)
            if cvd.trend=='RISING': sigs.append(1)
            elif cvd.trend=='FALLING': sigs.append(-1)
            if sigs:
                net=sum(sigs)/len(sigs)
                r.smart_money_direction='BUY' if net>0.3 else 'SELL' if net<-0.3 else 'NEUTRAL'
                r.footprint_confidence=_clip(abs(net))
            pp=(vp.poc-float(w['low'].min()))/(float(w['high'].max())-float(w['low'].min())+EPS)
            if pp<0.35 and r.smart_money_direction=='BUY': r.lifecycle_stage='ACCUMULATING'
            elif pp>0.65 and r.smart_money_direction=='SELL': r.lifecycle_stage='DISTRIBUTING'
            elif r.exhaustion_detected: r.lifecycle_stage='REVERSAL'
            elif pp<0.35: r.lifecycle_stage='MARKDOWN'
            elif pp>0.65: r.lifecycle_stage='MARKUP'
            else: r.lifecycle_stage='RANGING'
        except Exception as e: logger.debug("FP2:%s",e)
        return r

class _LiqLifecycle:
    def analyze(self,df,pools,sweep,ms,atr):
        r=LiquidityLifecycle()
        if not _ok(df,20) or atr<=0: return r
        try:
            cp=float(df['close'].iloc[-1])
            ap=[p for pl in pools.values() for p in pl if not p.is_swept]
            if not ap: return r
            near=min(ap,key=lambda p:abs(p.price-cp)); r.pool_formed_at=near.price
            da=abs(cp-near.price)/(atr+EPS)
            if not sweep.occurred:
                if da>5.0: r.stage='FORMATION'; r.completion_pct=0.0
                elif da>2.0: r.stage='ACCUMULATION'; r.completion_pct=round((5.0-da)/5.0*30,1)
                else: r.stage='TRIGGERING'; r.completion_pct=round(30+(2.0-da)/2.0*30,1)
            else:
                if not sweep.reversal_started: r.stage='POST_SWEEP'; r.completion_pct=60.0
                elif ms.get('mss'): r.stage='CONTINUATION'; r.completion_pct=75.0
                else: r.stage='POST_SWEEP'; r.completion_pct=65.0
            r.direction='BUY' if sweep.occurred and sweep.direction=='DOWN' else 'SELL' if sweep.occurred else ('BEAR' if near.price>cp else 'BULL')
            bc=0.40
            if near.equal_levels: bc+=0.15
            if near.touches>=2: bc+=0.10
            if sweep.occurred and sweep.volume_confirm: bc+=0.20
            r.confidence=_clip(bc)
        except Exception as e: logger.debug("LC2:%s",e)
        return r

class _SmartTrap:
    def detect(self,df,ms,sw,atr=0.0):
        res={'bull_trap':False,'bear_trap':False,'fakeout':False,'inducement':False,
             'trap_type':'NONE','strength':0.0,'direction':'NONE','description':''}
        if not _ok(df,15): return res
        if atr<=0: atr=_atr(df)
        try:
            lsh=ms.get('last_sh',0.0) or 0.0; lsl=ms.get('last_sl',0.0) or 0.0
            bd=ms.get('bos_direction'); l3=df.iloc[-4:]; cp=float(df['close'].iloc[-1]); eps=atr*0.08
            if bd=='UP' and lsh>0 and float(l3['high'].max())>lsh and cp<lsh-eps:
                av=float(df['tick_volume'].rolling(20).mean().iloc[-1]) if 'tick_volume' in df.columns else 1
                mv=float(l3['tick_volume'].max()) if 'tick_volume' in df.columns else 0
                res.update({'bull_trap':True,'trap_type':'BULL_TRAP','strength':min(1.0,0.65+(0.15 if mv>av*1.5 else 0)),'direction':'SELL','description':'Bull trap detected'})
                return res
            if bd=='DOWN' and lsl>0 and float(l3['low'].min())<lsl and cp>lsl+eps:
                av=float(df['tick_volume'].rolling(20).mean().iloc[-1]) if 'tick_volume' in df.columns else 1
                mv=float(l3['tick_volume'].max()) if 'tick_volume' in df.columns else 0
                res.update({'bear_trap':True,'trap_type':'BEAR_TRAP','strength':min(1.0,0.65+(0.15 if mv>av*1.5 else 0)),'direction':'BUY','description':'Bear trap detected'})
                return res
            if sw.sweep_type=='TURTLE_SOUP':
                res.update({'fakeout':True,'trap_type':'FAKEOUT','strength':sw.strength,'direction':sw.reversal_signal,'description':'Turtle Soup fakeout'})
        except Exception as e: logger.debug("ST2:%s",e)
        return res

class _CapEngine:
    def assess(self,df,symbol,vwap,vp,sweep,order_flow,market_struct,bsl_pools,ssl_pools,
               spread_pips=1.5,typical_spread_pips=1.5,session="LONDON",
               volatility_regime="NORMAL",atr=0.0,balance=1000.0):
        cpi=CapitalProtectionIndex()
        if not _ok(df,20): return cpi
        if atr<=0: atr=_atr(df)
        try:
            cp=float(df['close'].iloc[-1]); rr={}
            if 'tick_volume' in df.columns:
                av=float(df['tick_volume'].rolling(20).mean().iloc[-1]); cv=float(df['tick_volume'].iloc[-1])
                vr=_div(cv,av); rr['liquidity']=max(0,min(100,(1-vr)*50+50)) if vr<0.5 else max(0,min(40,(1-vr)*40))
            else: rr['liquidity']=50.0
            sr=_div(spread_pips,typical_spread_pips); rr['execution']=min(100,max(0,(sr-1)*50))
            rv=0.0
            if sweep.occurred and sweep.reversal_started: rv+=30
            if abs(vwap.sd_position)>=2.5: rv+=25
            if vp.poc>0 and abs(cp-vp.poc)<atr*0.3: rv+=15
            rr['reversal']=min(100,rv)
            mv=0.0
            if 'CHOCH' in str(market_struct.get('last_event','')): mv+=25
            if order_flow.dark_pool_signal: mv+=30; cpi.risk_warnings.append("Dark pool activity")
            rr['manipulation']=min(100,mv)
            sv=0.0
            for p in bsl_pools[:3]:
                if not p.is_swept and 0<(p.price-cp)/(atr+EPS)<2: sv+=25*p.quality()
            for p in ssl_pools[:3]:
                if not p.is_swept and 0<(cp-p.price)/(atr+EPS)<2: sv+=25*p.quality()
            rr['sweep']=min(100,sv)
            rr['spread']=min(100,max(0,(spread_pips-typical_spread_pips)/(typical_spread_pips+EPS)*100))
            rr['session']={'OVERLAP':10,'LONDON':15,'NEW_YORK':15,'ASIA':40,'OFF_PEAK':75}.get(session.upper(),40)
            rr['volatility']={'DEAD_MARKET':95,'HYPER_VOLATILE':90,'NEWS_SPIKE':85,'EXPANSION':35,'NORMAL':20,'COMPRESSION':30}.get(volatility_regime.upper(),40)
            if volatility_regime.upper() in ('HYPER_VOLATILE','NEWS_SPIKE','DEAD_MARKET'):
                cpi.hard_stop=True; cpi.hard_stop_reason=f"Vol regime {volatility_regime}"
                cpi.risk_warnings.append(cpi.hard_stop_reason)
            rr['dark_pool']=50.0 if order_flow.dark_pool_signal else 15.0
            cpi.liquidity_risk=round(rr.get('liquidity',50),1); cpi.execution_risk=round(rr.get('execution',50),1)
            cpi.reversal_risk=round(rr.get('reversal',0),1); cpi.manipulation_risk=round(rr.get('manipulation',0),1)
            cpi.sweep_risk=round(rr.get('sweep',0),1); cpi.spread_risk=round(rr.get('spread',0),1)
            cpi.session_risk=round(rr.get('session',40),1); cpi.volatility_risk=round(rr.get('volatility',20),1)
            w2={'liquidity':8,'execution':10,'reversal':12,'manipulation':10,'sweep':12,'spread':8,'session':10,'volatility':20,'dark_pool':10}
            tw=sum(w2.values())
            wr=sum(rr.get(k,50)*v for k,v in w2.items())/tw
            cpi.overall_score=round(max(0,100-wr),2)
            cpi.capital_protected=round(max(0,min(99.99999,99.99999-wr*0.5)),5)
            cpi.trade_quality_tier=cpi.tier()
            if cpi.overall_score>=75: cpi.max_safe_risk_pct=0.020; cpi.recommended_lot_mult=1.0
            elif cpi.overall_score>=55: cpi.max_safe_risk_pct=0.010; cpi.recommended_lot_mult=0.7
            elif cpi.overall_score>=40: cpi.max_safe_risk_pct=0.005; cpi.recommended_lot_mult=0.4
            else: cpi.max_safe_risk_pct=0.000; cpi.recommended_lot_mult=0.0
        except Exception as e: logger.debug("CPI2:%s",e)
        return cpi

class _DivEngine:
    def detect_rsi(self,df,lookback=DEFAULT_LOOKBACK,rsi_period=14):
        res={'regular_bullish':False,'regular_bearish':False,'hidden_bullish':False,'hidden_bearish':False,
             'rsi_current':50.0,'strength':0.0,'description':'','type':'NONE'}
        if not _ok(df,lookback+rsi_period+5): return res
        try:
            w=df.iloc[-lookback:]; d=w['close'].diff()
            g=d.clip(lower=0).ewm(com=rsi_period-1,adjust=False).mean()
            l=(-d).clip(lower=0).ewm(com=rsi_period-1,adjust=False).mean()
            rs=100-100/(1+g/(l+EPS)); cur=float(rs.dropna().iloc[-1]) if not rs.dropna().empty else 50.0
            res['rsi_current']=round(cur,2); pv2=w['close'].values.astype(float); rv2=rs.values.astype(float)
            if _SCIPY:
                pp,_=find_peaks(pv2,distance=5); pval,_=find_peaks(-pv2,distance=5)
                rp,_=find_peaks(rv2,distance=5); rval,_=find_peaks(-rv2,distance=5)
            else:
                def _pk(a): return [i for i in range(1,len(a)-1) if a[i-1]<a[i]>a[i+1]]
                def _vl(a): return [i for i in range(1,len(a)-1) if a[i-1]>a[i]<a[i+1]]
                pp=_pk(pv2); pval=_vl(pv2); rp=_pk(rv2); rval=_vl(rv2)
            if len(pval)>=2 and len(rval)>=2:
                pv1_=pv2[pval[-2]]; pv2_=pv2[pval[-1]]; rv1_=rv2[rval[-2]]; rv2_=rv2[rval[-1]]
                if pv2_<pv1_*0.999 and rv2_>rv1_*1.01:
                    res.update({'regular_bullish':True,'type':'REGULAR_BULLISH','strength':min(0.85,_div(rv2_-rv1_,abs(pv2_-pv1_)+EPS)*0.3+0.4),'description':'Regular Bullish Div'})
                elif pv2_>pv1_*1.001 and rv2_<rv1_*0.99:
                    res.update({'regular_bearish':True,'type':'REGULAR_BEARISH','strength':min(0.85,_div(rv1_-rv2_,abs(pv2_-pv1_)+EPS)*0.3+0.4),'description':'Regular Bearish Div'})
                if pv2_>pv1_ and rv2_<rv1_: res.update({'hidden_bullish':True,'type':'HIDDEN_BULLISH','description':'Hidden Bullish'})
                elif pv2_<pv1_ and rv2_>rv1_: res.update({'hidden_bearish':True,'type':'HIDDEN_BEARISH','description':'Hidden Bearish'})
        except Exception as e: logger.debug("RSI2:%s",e)
        return res
    def detect_macd(self,df,lookback=DEFAULT_LOOKBACK):
        res={'bullish':False,'bearish':False,'strength':0.0,'description':''}
        if not _ok(df,lookback+30): return res
        try:
            w=df.iloc[-lookback:]; c=w['close']
            ml=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean()
            mh=(ml-ml.ewm(span=9,adjust=False).mean()).values.astype(float); pv3=c.values.astype(float)
            if _SCIPY:
                pv_,_=find_peaks(-pv3,distance=5); mv_,_=find_peaks(-mh,distance=5)
                pp2,_=find_peaks(pv3,distance=5); mp2,_=find_peaks(mh,distance=5)
            else:
                def _pk(a): return [i for i in range(1,len(a)-1) if a[i-1]<a[i]>a[i+1]]
                def _vl(a): return [i for i in range(1,len(a)-1) if a[i-1]>a[i]<a[i+1]]
                pv_=_vl(pv3); mv_=_vl(mh); pp2=_pk(pv3); mp2=_pk(mh)
            if len(pv_)>=2 and len(mv_)>=2 and pv3[pv_[-1]]<pv3[pv_[-2]] and mh[mv_[-1]]>mh[mv_[-2]]:
                res.update({'bullish':True,'strength':0.70,'description':'MACD Bullish Div'})
            if len(pp2)>=2 and len(mp2)>=2 and pv3[pp2[-1]]>pv3[pp2[-2]] and mh[mp2[-1]]<mh[mp2[-2]]:
                res.update({'bearish':True,'strength':0.70,'description':'MACD Bearish Div'})
        except Exception as e: logger.debug("MACD2:%s",e)
        return res
    def detect_volume_price(self,df,lookback=DEFAULT_LOOKBACK):
        res={'divergence':False,'direction':'NONE','strength':0.0,'description':''}
        if not _ok(df,20): return res
        try:
            w=df.iloc[-lookback:]; ps=_lr_slope(w['close'].values[-10:]) if len(w)>=10 else 0
            vs=_lr_slope(w['tick_volume'].values.astype(float)[-10:]) if len(w)>=10 else 0
            if ps>0 and vs<-0.05: res.update({'divergence':True,'direction':'BEARISH','strength':0.65,'description':'Price up, volume down'})
            elif ps<0 and vs<-0.05: res.update({'divergence':True,'direction':'BULLISH','strength':0.65,'description':'Price down, volume down'})
        except Exception as e: logger.debug("VPD2:%s",e)
        return res

class _ConfluenceScorer:
    def score(self,ms,sw,of2,vsa,cvd,rsi_d,vwap,kz,pd2,mm,obs,fvgs,direction='BUY'):
        bull=bear=total=0.0
        total+=15
        mss=ms.get('mss'); choch=ms.get('choch'); bos=ms.get('bos_detected',False)
        if mss=='BUY': bull+=15
        elif mss=='SELL': bear+=15
        elif choch=='BULLISH_CHOCH': bull+=10
        elif choch=='BEARISH_CHOCH': bear+=10
        elif bos and ms.get('bos_direction')=='UP': bull+=7
        elif bos and ms.get('bos_direction')=='DOWN': bear+=7
        elif ms.get('current_structure')=='UPTREND': bull+=5
        elif ms.get('current_structure')=='DOWNTREND': bear+=5
        total+=15
        if sw.occurred and sw.reversal_signal=='BUY': bull+=15*sw.strength
        elif sw.occurred and sw.reversal_signal=='SELL': bear+=15*sw.strength
        elif sw.occurred: bull+=7; bear+=7
        total+=12
        if obs.get('bullish_obs'): bull+=6
        if obs.get('bearish_obs'): bear+=6
        if fvgs.get('bullish_fvgs'): bull+=4
        if fvgs.get('bearish_fvgs'): bear+=4
        total+=10
        if vsa.composite_man=='BUYING': bull+=10*vsa.strength
        elif vsa.composite_man=='SELLING': bear+=10*vsa.strength
        elif vsa.composite_man=='ACCUMULATING': bull+=6
        elif vsa.composite_man=='DISTRIBUTING': bear+=6
        total+=10
        if mm.direction=='BUY': bull+=10*mm.confidence
        elif mm.direction=='SELL': bear+=10*mm.confidence
        total+=8
        if cvd.divergence:
            if cvd.trend=='RISING': bull+=8
            elif cvd.trend=='FALLING': bear+=8
        elif cvd.trend=='RISING': bull+=4
        elif cvd.trend=='FALLING': bear+=4
        total+=8
        if rsi_d.get('regular_bullish'): bull+=8*rsi_d.get('strength',0.5)
        elif rsi_d.get('regular_bearish'): bear+=8*rsi_d.get('strength',0.5)
        total+=7
        if vwap.sd_position<=-2.0: bull+=7
        elif vwap.sd_position>=2.0: bear+=7
        total+=6
        if kz.get('active'):
            if direction=='BUY': bull+=6
            else: bear+=6
        total+=5
        if of2.large_order_est or of2.dark_pool_signal:
            if of2.dominant_side=='BUY': bull+=5
            elif of2.dominant_side=='SELL': bear+=5
        total+=4
        z=pd2.get('zone','EQUILIBRIUM')
        if z in ('DISCOUNT','DISCOUNT_EXTREME'): bull+=4
        elif z in ('PREMIUM','PREMIUM_EXTREME'): bear+=4
        if total<=0: total=1
        bs=min(100,bull/total*100); be=min(100,bear/total*100)
        cs=bs if direction=='BUY' else be if direction=='SELL' else max(bs,be)
        t='TIER_1' if cs>=80 else 'TIER_2' if cs>=65 else 'TIER_3' if cs>=50 else 'TIER_4' if cs>=35 else 'AVOID'
        rd='BUY' if bs>be*1.15 and bs>=45 else 'SELL' if be>bs*1.15 and be>=45 else 'NEUTRAL'
        return {'score':round(cs,1),'bull_score':round(bs,1),'bear_score':round(be,1),
                'net_score':round((bs-be+100)/2,1),'tier':t,'direction':rd,'quality':t,'confidence':round(cs/100,3)}

class _LiqScore:
    def compute(self,vp,vwap,cvd,sweep,of2,ms,pd2,kz):
        score=0.0; mx=0.0
        mx+=20
        if vp.poc>0: score+=10
        if vp.poc_strength>0.08: score+=5
        if not vp.balanced: score+=5
        mx+=20; sd=abs(vwap.sd_position)
        if sd>=2.0: score+=20
        elif sd>=1.5: score+=15
        elif sd>=1.0: score+=10
        elif sd>=0.5: score+=5
        mx+=15
        if cvd.divergence: score+=15
        elif cvd.exhaustion: score+=10
        elif abs(cvd.slope)>0.5: score+=7
        mx+=20
        if sweep.occurred and sweep.reversal_started: score+=20*sweep.strength
        elif sweep.occurred: score+=10*sweep.strength
        mx+=10
        if of2.absorption: score+=7
        if of2.large_order_est: score+=3
        mx+=10
        if kz.get('active'): score+=10*kz.get('bonus',0.1)/0.22
        mx+=15
        if ms.get('mss'): score+=15
        elif ms.get('choch'): score+=10
        elif ms.get('bos_detected'): score+=5
        n=round(min(100,score/max(mx,1)*100),1) if mx>0 else 0
        q='EXCELLENT' if n>=75 else 'GOOD' if n>=55 else 'FAIR' if n>=35 else 'POOR'
        return {'score':n,'quality':q,'raw':round(score,2),'max':mx}

class _StructureEngine:
    def order_blocks(self,df,lookback=DEFAULT_LOOKBACK):
        res={'bullish_obs':[],'bearish_obs':[],'bullish_bpr':[],'bearish_bpr':[]}
        if not _ok(df,lookback+5): return res
        try:
            w=df.iloc[-lookback:].reset_index(drop=True); ab=float(abs(w['close']-w['open']).mean()); n=len(w)
            bo=[]; beo=[]
            for i in range(1,n-2):
                bi=abs(float(w.iloc[i]['close'])-float(w.iloc[i]['open']))
                nb=abs(float(w.iloc[i+1]['close'])-float(w.iloc[i+1]['open']))
                if bi<EPS: continue
                if float(w.iloc[i]['close'])<float(w.iloc[i]['open']) and float(w.iloc[i+1]['close'])>float(w.iloc[i+1]['open']) and nb>=ab*1.4:
                    bo.append({'high':round(float(w.iloc[i]['high']),8),'low':round(float(w.iloc[i]['low']),8),'mid':round((float(w.iloc[i]['high'])+float(w.iloc[i]['low']))/2,8),'strength':round(nb/(ab+EPS),2),'class':'A' if nb>=ab*2.2 else 'B','idx':i})
                elif float(w.iloc[i]['close'])>float(w.iloc[i]['open']) and float(w.iloc[i+1]['close'])<float(w.iloc[i+1]['open']) and nb>=ab*1.4:
                    beo.append({'high':round(float(w.iloc[i]['high']),8),'low':round(float(w.iloc[i]['low']),8),'mid':round((float(w.iloc[i]['high'])+float(w.iloc[i]['low']))/2,8),'strength':round(nb/(ab+EPS),2),'class':'A' if nb>=ab*2.2 else 'B','idx':i})
            bo.sort(key=lambda x:x['strength'],reverse=True); beo.sort(key=lambda x:x['strength'],reverse=True)
            res['bullish_obs']=bo[:5]; res['bearish_obs']=beo[:5]
        except Exception as e: logger.debug("OB2:%s",e)
        return res
    def fair_value_gaps(self,df,atr=0.0,lookback=DEFAULT_LOOKBACK):
        res={'bullish_fvgs':[],'bearish_fvgs':[]}
        if not _ok(df,lookback+5): return res
        if atr<=0: atr=_atr(df)
        try:
            w=df.iloc[-lookback:].reset_index(drop=True)
            h=w['high'].values.astype(float); l=w['low'].values.astype(float)
            c=w['close'].values.astype(float); o=w['open'].values.astype(float)
            mg=atr*0.10; bl=[]; be2=[]
            for i in range(2,len(c)):
                d2=abs(c[i-1]-o[i-1])>=atr*0.35
                if l[i]>h[i-2] and (l[i]-h[i-2])>=mg:
                    g=l[i]-h[i-2]; bl.append({'top':round(l[i],8),'bottom':round(h[i-2],8),'mid':round((l[i]+h[i-2])/2,8),'size':round(g,8),'class':'A' if g>=atr*0.7 else 'B','displacement':d2,'idx':i})
                elif h[i]<l[i-2] and (l[i-2]-h[i])>=mg:
                    g=l[i-2]-h[i]; be2.append({'top':round(l[i-2],8),'bottom':round(h[i],8),'mid':round((l[i-2]+h[i])/2,8),'size':round(g,8),'class':'A' if g>=atr*0.7 else 'B','displacement':d2,'idx':i})
            bl.sort(key=lambda x:x['size'],reverse=True); be2.sort(key=lambda x:x['size'],reverse=True)
            res['bullish_fvgs']=bl[:5]; res['bearish_fvgs']=be2[:5]
        except Exception as e: logger.debug("FVG2:%s",e)
        return res
    def market_structure(self,df,lookback=DEFAULT_LOOKBACK):
        res={'current_structure':'RANGING','choch':None,'mss':None,'bos_detected':False,'bos_direction':None,
             'trend_score':0.0,'swing_highs':[],'swing_lows':[],'last_sh':0.0,'last_sl':0.0,
             'hh':0,'hl':0,'lh':0,'ll':0,'equal_highs':[],'equal_lows':[],'last_event':'NONE'}
        if not _ok(df,lookback+5): return res
        try:
            w=df.iloc[-lookback:].reset_index(drop=True); atr=_atr(df); eps=atr*0.012
            sh,sl=_find_swings(w,3,3)
            if len(sh)<2 or len(sl)<2: return res
            hh=hl=lh=ll=0; ha=w['high'].values.astype(float); la=w['low'].values.astype(float)
            for i in range(1,len(sh)):
                c=ha[sh[i]]; p=ha[sh[i-1]]
                if c>p+eps: hh+=1
                elif c<p-eps: lh+=1
            for i in range(1,len(sl)):
                c=la[sl[i]]; p=la[sl[i-1]]
                if c>p+eps: hl+=1
                elif c<p-eps: ll+=1
            b2=hh+hl; be3=lh+ll; t2=max(b2+be3,1); sc=(b2-be3)/t2
            st='UPTREND' if sc>=0.45 else 'DOWNTREND' if sc<=-0.45 else 'RANGING'
            lsh=ha[sh[-1]]; lsl=la[sl[-1]]; cp=float(df['close'].iloc[-1])
            body=abs(float(df['close'].iloc[-1])-float(df['open'].iloc[-1]))
            ch=None
            if st=='UPTREND' and cp<lsl-eps: ch='BEARISH_CHOCH'
            elif st=='DOWNTREND' and cp>lsh+eps: ch='BULLISH_CHOCH'
            bos=False; bd=None
            if body>=atr*0.35:
                if cp>lsh+eps: bos=True; bd='UP'
                elif cp<lsl-eps: bos=True; bd='DOWN'
            ms2=None
            if ch=='BULLISH_CHOCH' and bd=='UP': ms2='BUY'
            elif ch=='BEARISH_CHOCH' and bd=='DOWN': ms2='SELL'
            tol=atr*0.18; eqh=[]; eql=[]
            highs=[(i,ha[sh[i]]) for i in range(len(sh))]
            for i in range(len(highs)):
                for j in range(i+1,len(highs)):
                    if abs(highs[i][1]-highs[j][1])<tol: eqh.append({'level':round((highs[i][1]+highs[j][1])/2,8),'strength':0.85})
            lows=[(i,la[sl[i]]) for i in range(len(sl))]
            for i in range(len(lows)):
                for j in range(i+1,len(lows)):
                    if abs(lows[i][1]-lows[j][1])<tol: eql.append({'level':round((lows[i][1]+lows[j][1])/2,8),'strength':0.85})
            le='MSS_BUY' if ms2=='BUY' else 'MSS_SELL' if ms2=='SELL' else (ch if ch else (f'BOS_{bd}' if bos else 'NONE'))
            res.update({'current_structure':st,'choch':ch,'mss':ms2,'bos_detected':bos,'bos_direction':bd,
                        'trend_score':round(sc,3),'hh':hh,'hl':hl,'lh':lh,'ll':ll,
                        'swing_highs':[round(ha[i],8) for i in sh[-5:]],'swing_lows':[round(la[i],8) for i in sl[-5:]],
                        'last_sh':round(float(lsh),8),'last_sl':round(float(lsl),8),
                        'equal_highs':eqh[:3],'equal_lows':eql[:3],'last_event':le})
        except Exception as e: logger.debug("MS2:%s",e)
        return res
    def premium_discount(self,df,lookback=DEFAULT_LOOKBACK):
        res={'zone':'EQUILIBRIUM','equilibrium':0.0,'current_pct':0.5,'premium_hi':0.0,'premium_lo':0.0,
             'discount_hi':0.0,'discount_lo':0.0,'ote_hi':0.0,'ote_lo':0.0,'premium_discount_score':0.0,'in_ote':False}
        if not _ok(df,lookback): return res
        try:
            w=df.iloc[-lookback:]; hi=float(w['high'].max()); lo=float(w['low'].min())
            if hi<=lo: return res
            rng=hi-lo; eq=(hi+lo)/2; cp=float(df['close'].iloc[-1]); pct=_clip((cp-lo)/(rng+EPS),0,1)
            prhi=hi-rng*0.25; prlo=eq; dihi=eq; dilo=lo+rng*0.25
            otehi=hi-rng*0.618; otelo=hi-rng*0.786
            if cp>=prhi: z='PREMIUM_EXTREME'
            elif cp>=prlo: z='PREMIUM'
            elif cp<=dilo: z='DISCOUNT_EXTREME'
            elif cp<=dihi: z='DISCOUNT'
            else: z='EQUILIBRIUM'
            res.update({'zone':z,'equilibrium':round(eq,8),'current_pct':round(pct,3),
                        'premium_hi':round(prhi,8),'premium_lo':round(prlo,8),'discount_hi':round(dihi,8),'discount_lo':round(dilo,8),
                        'ote_hi':round(otehi,8),'ote_lo':round(otelo,8),'in_ote':(otelo<=cp<=otehi),
                        'premium_discount_score':round(abs(pct-0.5)*2,3)})
        except Exception as e: logger.debug("PD2:%s",e)
        return res
    def fibonacci_levels(self,df,lookback=DEFAULT_LOOKBACK):
        res={'levels':{},'extensions':{},'nearest':None,'nearest_dist_atr':999.0,'ote_zone':{}}
        if not _ok(df,lookback): return res
        try:
            w=df.iloc[-lookback:]; hi=float(w['high'].max()); lo=float(w['low'].min()); rng=hi-lo
            if rng<EPS: return res
            iu=float(df['close'].iloc[-1])>=float(df['close'].iloc[-lookback//2])
            fb=[0.0,0.236,0.382,0.5,0.618,0.705,0.786,1.0]; ex=[1.272,1.414,1.618,2.0,2.618]
            lvl={}; ext={}
            if iu:
                for f in fb: lvl[f"{f:.3f}"]=round(hi-rng*f,8)
                for f in ex: ext[f"{f:.3f}"]=round(lo+rng*f,8)
            else:
                for f in fb: lvl[f"{f:.3f}"]=round(lo+rng*f,8)
                for f in ex: ext[f"{f:.3f}"]=round(hi-rng*f,8)
            cp=float(df['close'].iloc[-1]); atr2=_atr(df)
            nr=min(lvl.items(),key=lambda x:abs(x[1]-cp),default=(None,None))
            res.update({'levels':lvl,'extensions':ext,'nearest':nr[0] if nr[1] else None,
                        'nearest_dist_atr':round(_div(abs(nr[1]-cp if nr[1] else 0),atr2),3),
                        'ote_zone':{'high':lvl.get('0.618',0.0),'low':lvl.get('0.786',0.0),'mid':(lvl.get('0.618',0.0)+lvl.get('0.786',0.0))/2}})
        except Exception as e: logger.debug("Fib2:%s",e)
        return res
    def imbalance_zones(self,df,lookback=DEFAULT_LOOKBACK):
        if not _ok(df,lookback+2): return []
        try:
            w=df.iloc[-lookback:].copy()
            w['body']=(w['close']-w['open']).abs(); w['range']=w['high']-w['low']
            w['wick']=w['range']-w['body']; w['imb']=(w['wick']-w['body']).clip(lower=0)
            w['mid']=(w['high']+w['low'])/2
            hi2=w['high'].max(); lo2=w['low'].min()
            if hi2<=lo2: return []
            bn=np.linspace(float(lo2),float(hi2),51); w['bin']=np.digitize(w['mid'].values,bn)-1; w['bin']=w['bin'].clip(0,49)
            grp=w.groupby('bin').agg(visits=('range','count'),imb_score=('imb','sum'),avg_body=('body','mean'),avg_wick=('wick','mean')).reset_index()
            zones=[]
            for _,r in grp.iterrows():
                if int(r['visits'])<=3 and r['imb_score']>0:
                    bi=int(r['bin'])
                    if bi>=len(bn)-1: continue
                    zones.append({'price_low':round(float(bn[bi]),8),'price_high':round(float(bn[bi+1]),8),'visits':int(r['visits']),'imb_score':round(float(r['imb_score']),4),'wick_body_ratio':round(_div(r['avg_wick'],r['avg_body']+EPS),2)})
            zones.sort(key=lambda z:z['imb_score'],reverse=True); return zones[:10]
        except Exception as e: logger.debug("IZ2:%s",e); return []
    def session_highs_lows(self,df):
        res={'ASIA':{'high':None,'low':None},'LONDON':{'high':None,'low':None},'NEW_YORK':{'high':None,'low':None},'current_session':'OFF_PEAK'}
        if not _ok(df,5) or 'time' not in df.columns: return res
        try:
            d=df.copy(); d['time']=pd.to_datetime(d['time']); d['hour']=d['time'].dt.hour; d['date']=d['time'].dt.date
            today=d['date'].iloc[-1]; tod=d[d['date']==today]; h=datetime.now(timezone.utc).hour
            for nm,(s,e) in {'ASIA':(0,9),'LONDON':(7,16),'NEW_YORK':(13,22)}.items():
                seg=tod[tod['hour'].between(s,e-1)]
                if not seg.empty: res[nm]={'high':round(float(seg['high'].max()),8),'low':round(float(seg['low'].min()),8)}
                if s<=h<e: res['current_session']=nm
        except Exception as e: logger.debug("SHL2:%s",e)
        return res
    def kill_zone_activity(self,df):
        res={'active':False,'name':'','bonus':0.0,'activity_score':0.0}
        kz={'LONDON_OPEN':((7,0),(9,30),0.18),'LONDON_PEAK':((9,30),(11,0),0.12),'NY_LONDON_OVL':((13,0),(16,0),0.22),'NY_OPEN':((13,0),(15,0),0.18),'LONDON_CLOSE':((15,0),(16,30),0.12),'ASIA_OPEN':((0,0),(2,30),0.08)}
        try:
            now=datetime.now(timezone.utc); h,m=now.hour,now.minute; cm=h*60+m; atr=_atr(df) if _ok(df,16) else 0.001
            best=None; bb=0.0
            for nm,(s,e,b) in kz.items():
                sm=s[0]*60+s[1]; em=e[0]*60+e[1]
                if sm<=cm<em and b>bb: best=nm; bb=b
            if best:
                lr=float(df.iloc[-1]['high']-df.iloc[-1]['low']) if _ok(df,1) else 0
                res.update({'active':True,'name':best,'bonus':bb,'activity_score':round(_div(lr,atr)*1.3,3)})
        except Exception as e: logger.debug("KZ2:%s",e)
        return res
    def manipulation_detection(self,df,lookback=DEFAULT_LOOKBACK):
        res={'manipulation_detected':False,'type':'NONE','strength':0.0,'iceberg':False,'spoofing':False,'dark_pool_est':False}
        if not _ok(df,20): return res
        try:
            atr=_atr(df); w=df.iloc[-20:].copy(); v=w['tick_volume'].astype(float); va=float(v.mean())
            prog=abs(float(w['close'].iloc[-1])-float(w['close'].iloc[0])); av2=float(v.rolling(5).mean().iloc[-1]); vc2=float(v.iloc[-1])
            ice=vc2>av2*2.5 and prog<atr*0.20
            sp2=False
            if len(v)>=3: sp2=float(v.iloc[-3])>av2*3.0 and float(w['close'].iloc[-1])<float(w['close'].iloc[-3])-atr*0.5
            h2=datetime.now(timezone.utc).hour; dp=ice and h2 in (0,1,7,8,13,14,22,23)
            det=ice or sp2; mt='ICEBERG' if ice else ('SPOOFING' if sp2 else 'NONE')
            res.update({'manipulation_detected':det,'type':mt,'strength':round(min(1.0,vc2/(av2+EPS)*0.25+0.3) if det else 0.0,3),'iceberg':ice,'spoofing':sp2,'dark_pool_est':dp})
        except Exception as e: logger.debug("Manip2:%s",e)
        return res
    def accumulation_distribution(self,df,lookback=DEFAULT_LOOKBACK):
        res={'ad_line':0.0,'trend':'NEUTRAL','divergence':False}
        if not _ok(df,lookback): return res
        try:
            w=df.iloc[-lookback:].copy(); h=w['high'].values.astype(float); l=w['low'].values.astype(float)
            c=w['close'].values.astype(float); v=w['tick_volume'].values.astype(float)
            clv=((c-l)-(h-c))/(h-l+EPS); ad=(clv*v).cumsum()
            cur=float(ad[-1]); sl=_lr_slope(ad[-10:]) if len(ad)>=10 else 0
            tr2='BULLISH' if sl>0 else 'BEARISH' if sl<0 else 'NEUTRAL'
            pc2=float(w['close'].iloc[-1]-w['close'].iloc[0]); div=(pc2<0 and cur>0) or (pc2>0 and cur<0)
            res.update({'ad_line':round(cur,2),'trend':tr2,'divergence':div,'ad_slope':round(sl,4)})
        except Exception as e: logger.debug("AD2:%s",e)
        return res
    def wyckoff_composite_man(self,df,lookback=DEFAULT_LOOKBACK):
        res={'phase':'UNKNOWN','confidence':0.0,'expected_move':'NONE','evidence':[]}
        if not _ok(df,lookback+5): return res
        try:
            w=df.iloc[-lookback:].copy(); hi=float(w['high'].max()); lo=float(w['low'].min()); rng=hi-lo
            cp=float(df['close'].iloc[-1]); mid=(hi+lo)/2; ev=[]
            if cp<mid:
                vf=float(w.iloc[:lookback//2]['tick_volume'].mean()); vl=float(w.iloc[lookback//2:]['tick_volume'].mean())
                if vl<vf*0.80: phase='ACCUMULATION'; conf=0.72; ev.append("Volume declining near lows")
                else: phase='ACCUMULATION_EARLY'; conf=0.45; ev.append("Price near lows")
            elif cp>mid+rng*0.30:
                vf=float(w.iloc[:lookback//2]['tick_volume'].mean()); vl=float(w.iloc[lookback//2:]['tick_volume'].mean())
                if vl>vf*1.20: phase='DISTRIBUTION'; conf=0.70; ev.append("Volume increasing near highs")
                else: phase='MARKUP'; conf=0.55; ev.append("Price near highs")
            else: phase='TRANSITION'; conf=0.30; ev.append("Price in middle range")
            mv2='UP' if 'ACCUM' in phase else 'DOWN' if 'DIST' in phase else 'NONE'
            res.update({'phase':phase,'confidence':round(conf,3),'expected_move':mv2,'evidence':ev,'range_high':round(hi,8),'range_low':round(lo,8),'range_mid':round(mid,8)})
        except Exception as e: logger.debug("WY2:%s",e)
        return res

# Instantiate compact engines
_VSA_E=_VSA(); _AUC_E=_AuctionEngine(); _MM_E=_MMEngine(); _IFP_E=_InstFootprint()
_LLC_E=_LiqLifecycle(); _ST_E=_SmartTrap(); _CAP_E=_CapEngine(); _DIV_E=_DivEngine()
_CONF_E=_ConfluenceScorer(); _LS_E=_LiqScore(); _SE=_StructureEngine()


# ==============================================================================
# MAIN ENGINE CLASS
# ==============================================================================

class LiquidityEngine:
    """LiquidityEngine v12.0.0 — Institutional Grade Hybrid AI"""
    def __init__(self,lookback=DEFAULT_LOOKBACK,verbose=False):
        self.lookback=lookback
        if verbose: logger.setLevel(logging.DEBUG)

    def compute_atr(self,df): return _atr(normalize_df(df),ATR_PERIOD)
    def compute_rsi(self,df,period=14):
        df=normalize_df(df)
        if not _ok(df,period+2): return 50.0
        d=df['close'].diff(); g=d.clip(lower=0).ewm(com=period-1,adjust=False).mean()
        l=(-d).clip(lower=0).ewm(com=period-1,adjust=False).mean()
        v=(100-100/(1+g/(l+EPS))).dropna(); return round(float(v.iloc[-1]),2) if not v.empty else 50.0
    def compute_vwap(self,df): return {k:getattr(VWAP_ENGINE.compute(normalize_df(df)),v) for k,v in [('vwap','vwap'),('upper_1sd','upper_1sd'),('upper_2sd','upper_2sd'),('upper_3sd','upper_3sd'),('lower_1sd','lower_1sd'),('lower_2sd','lower_2sd'),('lower_3sd','lower_3sd'),('std','std'),('price_relative_to_vwap','price_vs_vwap'),('sd_position','sd_position'),('deviation_level','deviation_level'),('anchored_vwap','anchored_vwap')]}
    def compute_cvd(self,df):
        r=CVD_ENGINE.compute(normalize_df(df),self.lookback)
        return {'cvd_current':r.current,'cvd_trend':r.trend,'divergence':r.divergence,'hidden_div':r.hidden_div,'exhaustion':r.exhaustion,'series':r.series_20,'strength':r.strength,'slope':r.slope,'delta_per_bar':r.delta_per_bar}
    def compute_volume_profile(self,df):
        r=VP_ENGINE.compute(normalize_df(df),self.lookback)
        return {'poc':r.poc,'value_area_low':r.val,'value_area_high':r.vah,'poc_strength':r.poc_strength,'hvn':r.hvn,'lvn':r.lvn,'top_zones':r.top_zones,'vpoc_migrating':r.vpoc_migrating,'vpoc_direction':r.vpoc_direction,'profile_shape':r.profile_shape,'single_prints':r.single_prints,'balanced':r.balanced}
    def compute_volatility_percentile(self,df):
        r=ADAPTIVE_VOL_ENGINE.compute(normalize_df(df),self.lookback)
        return {'percentile':r.percentile,'regime':r.regime,'atr':r.current_vol,'vol_ratio':r.vol_ratio,'garch_vol':r.estimated_garch_vol,'persistence':r.persistence,'vol_trend':r.vol_trend,'regime_bars':r.regime_bars}
    def volatility_regime(self,df): return ADAPTIVE_VOL_ENGINE.compute(normalize_df(df),self.lookback).regime
    def detect_poc_magnetism(self,df):
        df=normalize_df(df); vp=VP_ENGINE.compute(df,self.lookback); atr=_atr(df); cp=float(df['close'].iloc[-1]) if _ok(df,1) else 0.0
        if not vp.poc: return {'near_poc':False,'poc':None,'distance_atr':999.0}
        da=_div(abs(cp-vp.poc),atr); return {'near_poc':da<0.5,'poc':vp.poc,'distance_atr':round(da,3),'magnetism_score':round(max(0,1.0-da),3)}
    def compute_order_book_approx(self,df,symbol="XAUUSD"):
        r=OB_APPROX_ENGINE.compute(normalize_df(df),symbol,self.lookback)
        return {'bid_ask_imbalance':r.bid_ask_imbalance,'dominant_side':r.dominant_side,'estimated_bid_wall':r.estimated_bid_wall,'estimated_ask_wall':r.estimated_ask_wall,'stop_cluster_above':r.stop_cluster_above,'stop_cluster_below':r.stop_cluster_below,'large_order_detected':r.large_order_detected,'large_order_side':r.large_order_side,'iceberg_probability':r.iceberg_probability,'spoofing_probability':r.spoofing_probability,'market_depth_score':r.market_depth_score,'liquidity_imbalance_pct':r.liquidity_imbalance_pct,'ob_quality':r.ob_quality,'estimated_spread_pips':r.estimated_spread_pips}
    def compute_heatmap(self,df):
        r=HEATMAP_ENGINE.compute(normalize_df(df),self.lookback)
        return {'hot_zones':r.hot_zones,'cold_zones':r.cold_zones,'peak_activity_price':r.peak_activity_price,'lowest_activity_price':r.lowest_activity_price,'activity_centroid':r.activity_centroid,'thermal_asymmetry':r.thermal_asymmetry,'magnet_zone_hi':r.magnet_zone_hi,'magnet_zone_lo':r.magnet_zone_lo,'heatmap_direction':r.heatmap_direction}
    def detect_liquidity_pressure(self,df):
        r=OF_ENGINE.analyze(normalize_df(df),self.lookback)
        return {'pressure':r.pressure,'buy_pct':r.buy_pct,'sell_pct':r.sell_pct,'dominant_side':r.dominant_side,'kalman_pressure':r.kalman_pressure}
    def detect_order_flow_shift(self,df):
        r=OF_ENGINE.analyze(normalize_df(df),self.lookback)
        return {'shift':r.shift_detected,'to':r.shift_direction,'absorption':r.absorption,'exhaustion':r.exhaustion,'displacement':r.displacement,'large_order':r.large_order_est,'dark_pool':r.dark_pool_signal,'confidence':r.confidence,'kalman_pressure':r.kalman_pressure}
    def detect_absorption(self,df):
        r=OF_ENGINE.analyze(normalize_df(df),self.lookback)
        return {'absorption_detected':r.absorption,'exhaustion':r.exhaustion,'dark_pool':r.dark_pool_signal}
    def detect_sweeps(self,df):
        df=normalize_df(df); atr=_atr(df); sw=SWEEP_ENGINE.detect(df,atr=atr,lookback=self.lookback)
        return {'bear_sweep':sw.occurred and sw.direction=='UP','bull_sweep':sw.occurred and sw.direction=='DOWN','sweep_type':sw.sweep_type,'strength':sw.strength,'volume_confirm':sw.volume_confirm,'reversal':sw.reversal_started,'displacement':sw.displacement,'swept_level':sw.swept_level,'rejection_pips':sw.rejection_pips,'reversal_signal':sw.reversal_signal}
    def detect_stop_runs(self,df): return SWEEP_ENGINE.detect_stop_runs(normalize_df(df),_atr(normalize_df(df)))
    def detect_external_sweep_confirmation(self,df): return self.detect_sweeps(df)
    def detect_equal_highs_lows(self,df):
        s=_SE.market_structure(normalize_df(df),self.lookback)
        return {'equal_highs':s.get('equal_highs',[]),'equal_lows':s.get('equal_lows',[])}
    def detect_internal_external_probes(self,df):
        df=normalize_df(df); atr=_atr(df); w=df.iloc[-self.lookback:]
        rh=float(w['high'].max()); rl=float(w['low'].min()); rm=(rh+rl)/2; rec=df.iloc[-5:]; cp=float(df['close'].iloc[-1]); tol=atr*0.12
        eu=float(rec['high'].max())>=rh-tol; ed=float(rec['low'].min())<=rl+tol
        return {'internal':not eu and not ed,'external':eu or ed,'probe_direction':'UP' if eu else ('DOWN' if ed else 'INTERNAL'),'range_high':rh,'range_low':rl,'range_mid':rm}
    def detect_imbalance_zones(self,df): return _SE.imbalance_zones(normalize_df(df),self.lookback)
    def detect_liquidity_clusters(self,df): return VP_ENGINE.compute(normalize_df(df),self.lookback).top_zones
    def detect_premium_discount(self,df): return _SE.premium_discount(normalize_df(df),self.lookback)
    def compute_fibonacci_levels(self,df): return _SE.fibonacci_levels(normalize_df(df),self.lookback)
    def compute_swing_levels(self,df):
        df=normalize_df(df)
        if not _ok(df,self.lookback+5): return {'resistance':[],'support':[]}
        w=df.iloc[-self.lookback:].reset_index(drop=True); sh,sl=_find_swings(w,3,3); cp=float(df['close'].iloc[-1])
        rl=sorted([{'level':round(float(w.iloc[i]['high']),8),'idx':i} for i in sh if float(w.iloc[i]['high'])>cp],key=lambda x:x['level'])[:5]
        sl2=sorted([{'level':round(float(w.iloc[i]['low']),8),'idx':i} for i in sl if float(w.iloc[i]['low'])<cp],key=lambda x:x['level'],reverse=True)[:5]
        return {'resistance':rl,'support':sl2,'current_resistance':rl[0]['level'] if rl else None,'current_support':sl2[0]['level'] if sl2 else None}
    def detect_session_highs_lows(self,df): return _SE.session_highs_lows(normalize_df(df))
    def detect_kill_zone_activity(self,df): return _SE.kill_zone_activity(normalize_df(df))
    def detect_manipulation(self,df): return _SE.manipulation_detection(normalize_df(df),self.lookback)
    def detect_iceberg_orders(self,df):
        m=_SE.manipulation_detection(normalize_df(df),self.lookback)
        return {'iceberg_detected':m.get('iceberg',False),'strength':m.get('strength',0.0)}
    def detect_spoofing(self,df):
        m=_SE.manipulation_detection(normalize_df(df),self.lookback)
        return {'spoofing_detected':m.get('spoofing',False),'strength':m.get('strength',0.0)}
    def detect_order_blocks(self,df): return _SE.order_blocks(normalize_df(df),self.lookback)
    def detect_fair_value_gaps(self,df): df=normalize_df(df); return _SE.fair_value_gaps(df,_atr(df),self.lookback)
    def detect_breaker_blocks(self,df):
        df=normalize_df(df); obs=_SE.order_blocks(df,self.lookback)
        cp=float(df['close'].iloc[-1]); atr=_atr(df)
        res={'bullish_breakers':[],'bearish_breakers':[]}
        for ob in obs.get('bullish_obs',[]):
            if cp<ob['low']-atr*0.05: res['bearish_breakers'].append({**ob,'type':'bearish_breaker'})
        for ob in obs.get('bearish_obs',[]):
            if cp>ob['high']+atr*0.05: res['bullish_breakers'].append({**ob,'type':'bullish_breaker'})
        return res
    def detect_market_structure_shift(self,df): return _SE.market_structure(normalize_df(df),self.lookback)
    def detect_rsi_divergence(self,df): return _DIV_E.detect_rsi(normalize_df(df),self.lookback)
    def detect_composite_man_phase(self,df): return _SE.wyckoff_composite_man(normalize_df(df),self.lookback)
    def detect_smart_money_traps(self,df):
        df=normalize_df(df); ms=_SE.market_structure(df,self.lookback); sw=SWEEP_ENGINE.detect(df,atr=_atr(df),lookback=self.lookback)
        return _ST_E.detect(df,ms,sw,_atr(df))
    def analyze_liquidity_run(self,df):
        df=normalize_df(df); pools=LIQ_POOL_ENGINE.map_pools(df,lookback=self.lookback)
        sw=SWEEP_ENGINE.detect(df,atr=_atr(df),lookback=self.lookback); ms=_SE.market_structure(df,self.lookback)
        ta,tb,pb,ps=LIQ_POOL_ENGINE.identify_run_targets(pools,float(df['close'].iloc[-1]) if _ok(df,1) else 0,sw,ms,_atr(df))
        return {'target_above':ta,'target_below':tb,'probability_bull':pb,'probability_bear':ps,'likely_run':'BULL' if pb>ps else ('BEAR' if ps>pb else 'NEUTRAL'),'bsl_pools':[{'price':p.price,'strength':p.quality()} for p in pools.get('bsl',[])[:3]],'ssl_pools':[{'price':p.price,'strength':p.quality()} for p in pools.get('ssl',[])[:3]],'eqh':[{'level':p.price} for p in pools.get('eqh',[])[:2]],'eql':[{'level':p.price} for p in pools.get('eql',[])[:2]]}
    def compute_confluence_score(self,df):
        df=normalize_df(df); atr=_atr(df); ms=_SE.market_structure(df,self.lookback); sw=SWEEP_ENGINE.detect(df,atr=atr,lookback=self.lookback)
        of2=OF_ENGINE.analyze(df,self.lookback); vsa=_VSA_E.analyze(df,atr); cvd=CVD_ENGINE.compute(df,self.lookback)
        rsi=_DIV_E.detect_rsi(df,self.lookback); vw=VWAP_ENGINE.compute(df); kz=_SE.kill_zone_activity(df)
        pd3=_SE.premium_discount(df,self.lookback); obs=_SE.order_blocks(df,self.lookback); fvg=_SE.fair_value_gaps(df,atr,self.lookback)
        vp=VP_ENGINE.compute(df,self.lookback); mm=_MM_E.analyze(df,sw,ms,vw,vp,atr)
        msd=ms.get('mss') or ('BUY' if ms.get('trend_score',0)>0 else 'SELL')
        return _CONF_E.score(ms,sw,of2,vsa,cvd,rsi,vw,kz,pd3,mm,obs,fvg,direction=msd or 'BUY')
    def detect_accumulation_distribution(self,df): return _SE.accumulation_distribution(normalize_df(df),self.lookback)
    def liquidity_score(self,df):
        df=normalize_df(df); atr=_atr(df); vp=VP_ENGINE.compute(df,self.lookback); vw=VWAP_ENGINE.compute(df)
        cvd=CVD_ENGINE.compute(df,self.lookback); sw=SWEEP_ENGINE.detect(df,atr=atr,lookback=self.lookback)
        of2=OF_ENGINE.analyze(df,self.lookback); ms=_SE.market_structure(df,self.lookback)
        pd3=_SE.premium_discount(df,self.lookback); kz=_SE.kill_zone_activity(df)
        return _LS_E.compute(vp,vw,cvd,sw,of2,ms,pd3,kz)

    def get_snapshot(self,df,symbol="XAUUSD",balance=1000.0,spread_pips=1.5):
        return self.get_full_analysis(df,symbol=symbol,balance=balance,spread_pips=spread_pips).to_dict()

    def get_full_analysis(self,df,symbol="XAUUSD",balance=1000.0,spread_pips=1.5):
        df=normalize_df(df); atr=_atr(df); cp=float(df['close'].iloc[-1]) if _ok(df,1) else 0.0
        snap=LiquiditySnapshot(symbol=symbol,timestamp=datetime.now(timezone.utc),current_price=cp,atr=round(atr,8))
        snap.vwap=VWAP_ENGINE.compute(df); snap.volume_profile=VP_ENGINE.compute(df,self.lookback)
        snap.cvd=CVD_ENGINE.compute(df,self.lookback); snap.sweeps=SWEEP_ENGINE.detect(df,atr=atr,lookback=self.lookback)
        snap.order_flow=OF_ENGINE.analyze(df,self.lookback)
        snap.order_book_approx=OB_APPROX_ENGINE.compute(df,symbol,self.lookback)
        snap.heatmap=HEATMAP_ENGINE.compute(df,self.lookback)
        snap.volatility_regime=ADAPTIVE_VOL_ENGINE.compute(df,self.lookback)
        pools=LIQ_POOL_ENGINE.map_pools(df,symbol,self.lookback)
        snap.bsl_pools=pools.get('bsl',[]); snap.ssl_pools=pools.get('ssl',[]); snap.eqh_pools=pools.get('eqh',[]); snap.eql_pools=pools.get('eql',[])
        ms=_SE.market_structure(df,self.lookback); snap.market_structure=ms
        snap.run_target_above,snap.run_target_below,snap.run_probability_bull,snap.run_probability_bear=LIQ_POOL_ENGINE.identify_run_targets(pools,cp,snap.sweeps,ms,atr)
        pd3=_SE.premium_discount(df,self.lookback); snap.premium_discount=pd3; snap.equilibrium=pd3.get('equilibrium',0.0); snap.ote_zone_hi=pd3.get('ote_hi',0.0); snap.ote_zone_lo=pd3.get('ote_lo',0.0)
        snap.vsa=_VSA_E.analyze(df,atr); snap.market_maker=_MM_E.analyze(df,snap.sweeps,ms,snap.vwap,snap.volume_profile,atr)
        snap.auction=_AUC_E.analyze(df,snap.volume_profile,snap.vwap,atr)
        snap.inst_footprint=_IFP_E.analyze(df,snap.cvd,snap.vsa,snap.volume_profile,snap.vwap,self.lookback)
        snap.liq_lifecycle=_LLC_E.analyze(df,pools,snap.sweeps,ms,atr)
        snap.order_blocks=_SE.order_blocks(df,self.lookback); snap.fvg=_SE.fair_value_gaps(df,atr,self.lookback)
        snap.breaker_blocks={'bullish_breakers':[],'bearish_breakers':[]}
        for ob in snap.order_blocks.get('bullish_obs',[]):
            if cp<ob['low']-atr*0.05: snap.breaker_blocks['bearish_breakers'].append({**ob,'type':'bearish_breaker'})
        for ob in snap.order_blocks.get('bearish_obs',[]):
            if cp>ob['high']+atr*0.05: snap.breaker_blocks['bullish_breakers'].append({**ob,'type':'bullish_breaker'})
        snap.order_blocks['bullish_bpr']=[]; snap.order_blocks['bearish_bpr']=[]
        for ob in snap.order_blocks.get('bullish_obs',[]):
            for fvg2 in snap.fvg.get('bullish_fvgs',[]):
                oh=min(ob['high'],fvg2['top']); ol=max(ob['low'],fvg2['bottom'])
                if oh>ol: snap.order_blocks['bullish_bpr'].append({'top':oh,'bottom':ol,'mid':(oh+ol)/2})
        for ob in snap.order_blocks.get('bearish_obs',[]):
            for fvg2 in snap.fvg.get('bearish_fvgs',[]):
                oh=min(ob['high'],fvg2['top']); ol=max(ob['low'],fvg2['bottom'])
                if oh>ol: snap.order_blocks['bearish_bpr'].append({'top':oh,'bottom':ol,'mid':(oh+ol)/2})
        snap.manipulation=_SE.manipulation_detection(df,self.lookback)
        snap.dark_pool={'estimated':snap.manipulation.get('dark_pool_est',False),'signal':snap.order_flow.dark_pool_signal}
        snap.rsi_divergence=_DIV_E.detect_rsi(df,self.lookback); snap.macd_divergence=_DIV_E.detect_macd(df,self.lookback); snap.volume_divergence=_DIV_E.detect_volume_price(df,self.lookback)
        snap.smart_traps=_ST_E.detect(df,ms,snap.sweeps,atr); snap.session_data=_SE.session_highs_lows(df); snap.kill_zone=_SE.kill_zone_activity(df)
        snap.imbalance_zones=_SE.imbalance_zones(df,self.lookback); snap.fibonacci=_SE.fibonacci_levels(df,self.lookback)
        snap.liquidity_score=_LS_E.compute(snap.volume_profile,snap.vwap,snap.cvd,snap.sweeps,snap.order_flow,ms,pd3,snap.kill_zone)
        msd=ms.get('mss') or ('BUY' if ms.get('trend_score',0)>0 else 'SELL')
        snap.confluence_score=_CONF_E.score(ms,snap.sweeps,snap.order_flow,snap.vsa,snap.cvd,snap.rsi_divergence,snap.vwap,snap.kill_zone,pd3,snap.market_maker,snap.order_blocks,snap.fvg,direction=msd or 'BUY')
        vol_r=snap.volatility_regime.regime; sess=snap.session_data.get('current_session','OFF_PEAK')
        tsp=float((cfg.get_symbol_info(symbol) or {}).get('spread_typical_pips',1.5)) if _CFG else 1.5
        snap.capital_protection=_CAP_E.assess(df,symbol,snap.vwap,snap.volume_profile,snap.sweeps,snap.order_flow,ms,snap.bsl_pools,snap.ssl_pools,spread_pips,tsp,sess,vol_r,atr,balance)
        snap.poc={'price':snap.volume_profile.poc,'poc_strength':snap.volume_profile.poc_strength,'value_area_high':snap.volume_profile.vah,'value_area_low':snap.volume_profile.val}
        snap.order_flow_shift={'shift':snap.order_flow.shift_detected,'to':snap.order_flow.shift_direction,'pressure':snap.order_flow.pressure,'absorption':snap.order_flow.absorption}
        snap.pools_top_zones=snap.volume_profile.top_zones
        return snap


# ==============================================================================
# PUBLIC API
# ==============================================================================

_ENGINES2: Dict[int, LiquidityEngine] = {}
_LOCK2 = threading.Lock()

def _engine(lookback=DEFAULT_LOOKBACK):
    with _LOCK2:
        if lookback not in _ENGINES2: _ENGINES2[lookback]=LiquidityEngine(lookback=lookback)
        return _ENGINES2[lookback]

def get_snapshot(df,symbol="XAUUSD",lookback=DEFAULT_LOOKBACK): return _engine(lookback).get_snapshot(normalize_df(df),symbol=symbol)
def get_full_analysis(df,symbol="XAUUSD",lookback=DEFAULT_LOOKBACK): return _engine(lookback).get_full_analysis(normalize_df(df),symbol=symbol)
def get_sweeps(df,lookback=DEFAULT_LOOKBACK): return _engine(lookback).detect_sweeps(normalize_df(df))
def get_order_blocks(df,lookback=DEFAULT_LOOKBACK): return _engine(lookback).detect_order_blocks(normalize_df(df))
def get_fair_value_gaps(df,lookback=DEFAULT_LOOKBACK): return _engine(lookback).detect_fair_value_gaps(normalize_df(df))
def get_market_structure(df,lookback=DEFAULT_LOOKBACK): return _engine(lookback).detect_market_structure_shift(normalize_df(df))
def get_confluence(df,lookback=DEFAULT_LOOKBACK): return _engine(lookback).compute_confluence_score(normalize_df(df))
def get_wyckoff_phase(df,lookback=DEFAULT_LOOKBACK): return _engine(lookback).detect_composite_man_phase(normalize_df(df))
def get_liquidity_run_targets(df,lookback=DEFAULT_LOOKBACK): return _engine(lookback).analyze_liquidity_run(normalize_df(df))
def get_smart_money_traps(df,lookback=DEFAULT_LOOKBACK): return _engine(lookback).detect_smart_money_traps(normalize_df(df))
def get_rsi_divergence(df,lookback=DEFAULT_LOOKBACK): return _engine(lookback).detect_rsi_divergence(normalize_df(df))
def get_premium_discount(df,lookback=DEFAULT_LOOKBACK): return _engine(lookback).detect_premium_discount(normalize_df(df))
def get_vwap(df): return _engine().compute_vwap(normalize_df(df))
def get_volume_profile(df,lookback=DEFAULT_LOOKBACK): return _engine(lookback).compute_volume_profile(normalize_df(df))
def get_order_book_approx(df,symbol="XAUUSD",lookback=DEFAULT_LOOKBACK): return _engine(lookback).compute_order_book_approx(normalize_df(df),symbol)
def get_heatmap(df,lookback=DEFAULT_LOOKBACK): return _engine(lookback).compute_heatmap(normalize_df(df))
def get_volatility_regime(df,lookback=DEFAULT_LOOKBACK): return _engine(lookback).compute_volatility_percentile(normalize_df(df))
def get_capital_protection(df,symbol="XAUUSD",lookback=DEFAULT_LOOKBACK):
    snap=get_full_analysis(df,symbol,lookback); cpi=snap.capital_protection
    return {'score':cpi.overall_score,'tier':cpi.tier(),'capital_protected':cpi.capital_protected,'hard_stop':cpi.hard_stop,'warnings':cpi.risk_warnings,'max_risk_pct':cpi.max_safe_risk_pct,'lot_mult':cpi.recommended_lot_mult}


# ==============================================================================
# SELF-TEST
# ==============================================================================

def _run_self_test():
    print("\n"+"="*75); print("  LIQUIDITY_ENGINE_ULTIMATE v12.0.0 — SELF-TEST"); print("="*75)
    np.random.seed(42); n=500
    prices=pd.Series(2000.0+np.cumsum(np.random.randn(n)*2.5)); noise=np.random.randn(n)*0.5
    df=pd.DataFrame({'time':pd.date_range(end=datetime.now(timezone.utc),periods=n,freq='5min'),'open':prices+noise,'high':prices+np.abs(np.random.randn(n))*4+0.5,'low':prices-np.abs(np.random.randn(n))*4-0.5,'close':prices,'tick_volume':np.random.randint(200,10000,n).astype(float),'spread':np.random.uniform(0.1,0.5,n)})
    df['high']=df[['open','high','close']].max(axis=1); df['low']=df[['open','low','close']].min(axis=1)
    engine=LiquidityEngine(lookback=100,verbose=False); passed=0; failed=0
    def ok(name,cond,info=""):
        nonlocal passed,failed
        if cond: passed+=1; print(f"  [OK]  {name}")
        else: failed+=1; print(f"  [FAIL]{name} {info}")
    ok("normalize_df",'close' in normalize_df(df).columns)
    ok("compute_atr>0",engine.compute_atr(df)>0)
    ok("compute_rsi 0-100",0<engine.compute_rsi(df)<100)
    vw=VWAP_ENGINE.compute(normalize_df(df)); ok("VWAP>0",vw.vwap>0); ok("VWAP SD ordered",vw.upper_3sd>vw.upper_2sd>vw.upper_1sd>vw.vwap)
    vp=VP_ENGINE.compute(normalize_df(df),100); ok("VP poc>0",vp.poc>0); ok("VP vah>=val",vp.vah>=vp.val)
    cvd=CVD_ENGINE.compute(normalize_df(df),100); ok("CVD trend valid",cvd.trend in ('RISING','FALLING','FLAT'))
    ob=OB_APPROX_ENGINE.compute(normalize_df(df),"XAUUSDm",100); ok("OB imbalance range",-1<=ob.bid_ask_imbalance<=1); ok("OB dominant valid",ob.dominant_side in ('BUY','SELL','NEUTRAL'))
    hm=HEATMAP_ENGINE.compute(normalize_df(df),100); ok("Heatmap hot list",isinstance(hm.hot_zones,list)); ok("Heatmap dir valid",hm.heatmap_direction in ('BULL','BEAR','NEUTRAL'))
    vr=ADAPTIVE_VOL_ENGINE.compute(normalize_df(df),100); ok("Vol regime valid",vr.regime in ('DEAD_MARKET','COMPRESSION','NORMAL','EXPANSION','NEWS_SPIKE','HYPER_VOLATILE')); ok("Vol pct 0-100",0<=vr.percentile<=100)
    sw=SWEEP_ENGINE.detect(normalize_df(df),atr=_atr(normalize_df(df)),lookback=100); ok("Sweep type",isinstance(sw,SweepResult))
    of2=OF_ENGINE.analyze(normalize_df(df),100); ok("OF pressure range",-1<=of2.pressure<=1); ok("OF kalman",abs(of2.kalman_pressure)<=1.5)
    vsa=_VSA_E.analyze(normalize_df(df),_atr(normalize_df(df))); ok("VSA signal",isinstance(vsa.signal,str)); ok("VSA CM valid",vsa.composite_man in ('BUYING','SELLING','DISTRIBUTING','ACCUMULATING','NEUTRAL'))
    pools=LIQ_POOL_ENGINE.map_pools(normalize_df(df),"XAUUSDm",100); ok("BSL list",isinstance(pools.get('bsl'),list)); ok("SSL list",isinstance(pools.get('ssl'),list))
    ms=_SE.market_structure(normalize_df(df),100); ok("MS dict",'current_structure' in ms); ok("MS mss field",'mss' in ms)
    tests=[
        ("compute_vwap",lambda:engine.compute_vwap(df)),("compute_cvd",lambda:engine.compute_cvd(df)),
        ("compute_vol_profile",lambda:engine.compute_volume_profile(df)),("detect_sweeps",lambda:engine.detect_sweeps(df)),
        ("detect_stop_runs",lambda:engine.detect_stop_runs(df)),("detect_order_blocks",lambda:engine.detect_order_blocks(df)),
        ("detect_fvg",lambda:engine.detect_fair_value_gaps(df)),("detect_breakers",lambda:engine.detect_breaker_blocks(df)),
        ("detect_ms",lambda:engine.detect_market_structure_shift(df)),("detect_rsi_div",lambda:engine.detect_rsi_divergence(df)),
        ("detect_prem_disc",lambda:engine.detect_premium_discount(df)),("compute_fib",lambda:engine.compute_fibonacci_levels(df)),
        ("detect_imbalance",lambda:engine.detect_imbalance_zones(df)),("detect_sessions",lambda:engine.detect_session_highs_lows(df)),
        ("detect_kz",lambda:engine.detect_kill_zone_activity(df)),("detect_manip",lambda:engine.detect_manipulation(df)),
        ("detect_traps",lambda:engine.detect_smart_money_traps(df)),("liq_run",lambda:engine.analyze_liquidity_run(df)),
        ("confluence",lambda:engine.compute_confluence_score(df)),("liq_score",lambda:engine.liquidity_score(df)),
        ("wyckoff",lambda:engine.detect_composite_man_phase(df)),("accum_dist",lambda:engine.detect_accumulation_distribution(df)),
        ("order_book_approx",lambda:engine.compute_order_book_approx(df,"XAUUSDm")),("heatmap",lambda:engine.compute_heatmap(df)),
        ("vol_regime",lambda:engine.compute_volatility_percentile(df)),("get_snapshot",lambda:engine.get_snapshot(df,symbol="XAUUSDm")),
        ("get_full",lambda:engine.get_full_analysis(df,symbol="XAUUSDm")),
        ("API:snapshot",lambda:get_snapshot(df,"XAUUSDm")),("API:sweeps",lambda:get_sweeps(df)),
        ("API:obs",lambda:get_order_blocks(df)),("API:fvg",lambda:get_fair_value_gaps(df)),
        ("API:ms",lambda:get_market_structure(df)),("API:confluence",lambda:get_confluence(df)),
        ("API:wyckoff",lambda:get_wyckoff_phase(df)),("API:ob_approx",lambda:get_order_book_approx(df,"XAUUSDm")),
        ("API:heatmap",lambda:get_heatmap(df)),("API:vol",lambda:get_volatility_regime(df)),
        ("API:cap_prot",lambda:get_capital_protection(df,"XAUUSDm")),("API:full",lambda:get_full_analysis(df,"XAUUSDm")),
    ]
    print(f"\n  -- Method Tests ({len(tests)}) --")
    for nm,fn in tests:
        try: r=fn(); ok(nm,r is not None)
        except Exception as e: failed+=1; print(f"  [FAIL]{nm} ERR:{e}")
    snap=engine.get_snapshot(df,symbol="XAUUSDm")
    req=['sweeps','poc','vwap','order_flow_shift','imbalance_zones','premium_discount','pools_top_zones','manipulation','liquidity_score','market_structure','order_blocks','fvg','capital_protection','run_target_above','run_target_below','market_maker','vsa','auction','equilibrium','order_book_approx','heatmap','inst_footprint','liq_lifecycle','volatility_regime']
    miss=[k for k in req if k not in snap]; ok("Snapshot keys complete",len(miss)==0,f"Missing:{miss}")
    print("\n"+"─"*75)
    print(f"  Tests:{passed+failed} | Passed:{passed} | {'FAILED:'+str(failed) if failed else 'ALL PASSED'}")
    print("─"*75)
    ls=snap.get('liquidity_score',{}); cp2=snap.get('capital_protection',{})
    print(f"\n  Liquidity Score   : {ls.get('score',0):.1f}/100 [{ls.get('quality','?')}]")
    print(f"  Capital Protected : {cp2.get('protected_pct',99.99999):.5f}%")
    print(f"  Trade Tier        : {cp2.get('tier','?')}")
    print(f"  Hard Stop         : {cp2.get('hard_stop',False)}")
    print(f"  OB Approx Side    : {snap.get('order_book_approx',{}).get('dominant_side','?')}")
    print(f"  Heatmap Direction : {snap.get('heatmap',{}).get('heatmap_direction','?')}")
    print(f"  Lifecycle Stage   : {snap.get('liq_lifecycle',{}).get('stage','?')}")
    print(f"  Vol Regime        : {snap.get('volatility_regime',{}).get('regime','?')}")
    print("="*75+"\n")

if __name__=="__main__":
    import sys; args=sys.argv[1:]
    if not args or args[0]=="test": _run_self_test()
    else: print("USAGE: python LIQUIDITY_ENGINE_ULTIMATE.py test")

# Alias engines for compatibility
SWEEP_ENGINE = SweepDetectionEngine()
OF_ENGINE_ALIAS = OF_ENGINE
LIQ_POOL_ENGINE_ALIAS = LIQ_POOL_ENGINE
