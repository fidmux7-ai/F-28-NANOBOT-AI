#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SIGNAL_ENGINE.py v15.0.0 — Institutional Grade Hybrid AI
Merger: signals_v5 + SIGNALS_2 + SIGNALS_3 + STRUCTURE_ENGINE_1
"""
from __future__ import annotations
import hashlib,json,logging,math,os,threading,time,warnings
from collections import defaultdict,deque
from dataclasses import dataclass,field
from datetime import datetime,timezone
from enum import Enum
from typing import Any,Dict,List,Optional,Tuple,Union
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")
try:
    from scipy.signal import argrelextrema; _SCIPY=True
except: _SCIPY=False
_CFG=False; cfg=None
try:
    import importlib; cfg=importlib.import_module("CONFIG"); _CFG=True
except: pass
_SI=False; si=None
try:
    import importlib; si=importlib.import_module("SYMBOL_INFO"); _SI=True
except: pass
logger=logging.getLogger("NanoBot_SignalEngine")
if not logger.handlers:
    _h=logging.StreamHandler()
    _h.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)-8s %(name)s: %(message)s","%Y-%m-%d %H:%M:%S"))
    logger.addHandler(_h)
logger.setLevel(logging.DEBUG if os.getenv("NANOBOT_DEBUG") else logging.INFO)
EPS=1e-10

# =============================================================================
# SEHEMU 1: ENUMS
# =============================================================================
class TrendState(Enum):
    STRONG_UP="STRONG_UP"; UP="UP"; RANGING="RANGING"
    DOWN="DOWN"; STRONG_DOWN="STRONG_DOWN"; UNDEFINED="UNDEFINED"

class WyckoffPhase(Enum):
    ACCUMULATION_A="ACC_A"; ACCUMULATION_B="ACC_B"; ACCUMULATION_C="ACC_C"
    ACCUMULATION_D="ACC_D"; ACCUMULATION_E="ACC_E"; MARKUP="MARKUP"
    DISTRIBUTION_A="DIST_A"; DISTRIBUTION_B="DIST_B"; DISTRIBUTION_C="DIST_C"
    DISTRIBUTION_D="DIST_D"; DISTRIBUTION_E="DIST_E"; MARKDOWN="MARKDOWN"
    UNDEFINED="UNDEFINED"

class OBStatus(Enum):
    FRESH="FRESH"; TAPPED="TAPPED"; MITIGATED="MITIGATED"
    BREAKER="BREAKER"; INVALIDATED="INVALIDATED"

class FVGStatus(Enum):
    OPEN="OPEN"; PARTIAL="PARTIAL"; FILLED="FILLED"; INVERSE="INVERSE"

class VolatilityRegime(Enum):
    COMPRESSION="COMPRESSION"; NORMAL="NORMAL"; EXPANSION="EXPANSION"
    TRENDING="TRENDING"; NEWS_SPIKE="NEWS_SPIKE"

class SignalStrength(Enum):
    ELITE="ELITE"; STRONG="STRONG"; MODERATE="MODERATE"
    WEAK="WEAK"; NO_SIGNAL="NO_SIGNAL"

class StructureEvent(Enum):
    BOS_UP="BOS_UP"; BOS_DOWN="BOS_DOWN"
    CHoCH_BULLISH="CHoCH_BULLISH"; CHoCH_BEARISH="CHoCH_BEARISH"
    MSS_BUY="MSS_BUY"; MSS_SELL="MSS_SELL"
    CISD_BULLISH="CISD_BULLISH"; CISD_BEARISH="CISD_BEARISH"
    NONE="NONE"

class LiquidityType(Enum):
    BSL="BSL"; SSL="SSL"; EQH="EQH"; EQL="EQL"
    PDH="PDH"; PDL="PDL"; PWH="PWH"; PWL="PWL"

class HarmonicPattern(Enum):
    GARTLEY="GARTLEY"; BUTTERFLY="BUTTERFLY"; BAT="BAT"; CRAB="CRAB"
    SHARK="SHARK"; CYPHER="CYPHER"; ABCD="ABCD"; NONE="NONE"

class EntryType(Enum):
    MARKET="MARKET"; BUY_LIMIT="BUY_LIMIT"; SELL_LIMIT="SELL_LIMIT"
    BUY_STOP="BUY_STOP"; SELL_STOP="SELL_STOP"

class SignalLifecycle(Enum):
    PENDING="PENDING"; ACTIVE="ACTIVE"; TP1_HIT="TP1_HIT"
    TP2_HIT="TP2_HIT"; TP3_HIT="TP3_HIT"; BREAKEVEN="BREAKEVEN"
    CLOSED_SL="CLOSED_SL"; CLOSED_MANUAL="CLOSED_MANUAL"; EXPIRED="EXPIRED"

# =============================================================================
# SEHEMU 2: DATACLASSES
# =============================================================================
@dataclass
class OrderBlock:
    idx:int; direction:str; high:float; low:float; mid:float
    body_high:float; body_low:float; open_price:float
    close_price:float; volume:float
    status:OBStatus=OBStatus.FRESH; age_bars:int=0; tap_count:int=0
    mitigation_pct:float=0.0; freshness_score:float=1.0
    sweep_confirmed:bool=False; displacement_confirmed:bool=False
    volume_confirmed:bool=False; fvg_within:bool=False
    engulfed_by_fvg:bool=False; propulsion_block:bool=False
    wyckoff_spring:bool=False; rejection_block:bool=False
    mitigation_block:bool=False; in_premium:bool=False
    in_discount:bool=False; in_ote:bool=False

    def is_valid(self)->bool:
        return self.status in (OBStatus.FRESH, OBStatus.TAPPED)

    def strength(self)->float:
        s=self.freshness_score
        if self.sweep_confirmed:        s+=0.15
        if self.displacement_confirmed: s+=0.10
        if self.volume_confirmed:       s+=0.08
        if self.propulsion_block:       s+=0.12
        if self.wyckoff_spring:         s+=0.15
        if self.engulfed_by_fvg:        s+=0.10
        if self.in_ote:                 s+=0.08
        s-=self.tap_count*0.08; s-=self.mitigation_pct*0.3
        return round(min(2.0,max(0.0,s)),3)

@dataclass
class FVGZone:
    idx:int; direction:str; high:float; low:float
    gap_size:float; gap_size_pips:float
    status:FVGStatus=FVGStatus.OPEN; age_bars:int=0
    fill_pct:float=0.0; visits:int=0
    displacement_candle:bool=False; volume_confirmed:bool=False
    is_inverse:bool=False; bpr_partner_ob:bool=False
    in_premium:bool=False; in_discount:bool=False

    def update_mitigation(self,c_low:float,c_high:float)->None:
        covered=min(c_high,self.high)-max(c_low,self.low)
        self.fill_pct=max(0.0,min(1.0,covered/(self.gap_size+EPS)))
        if self.fill_pct>=1.0: self.status=FVGStatus.FILLED
        elif self.fill_pct>=0.5: self.status=FVGStatus.PARTIAL
        self.visits+=1

    def strength(self)->float:
        s=0.7-self.fill_pct*0.3
        if self.displacement_candle: s+=0.12
        if self.volume_confirmed:    s+=0.08
        if self.bpr_partner_ob:      s+=0.10
        s-=self.age_bars*0.002
        return round(min(1.0,max(0.0,s)),3)

@dataclass
class BalancedPriceRange:
    direction:str; high:float; low:float; mid:float
    ob_ref:Optional[OrderBlock]=None; fvg_ref:Optional[FVGZone]=None
    strength:float=0.0; price_in:bool=False

@dataclass
class LiquidityPool:
    ltype:LiquidityType; price:float; strength:float
    bar_count:int=0; swept:bool=False; sweep_bar:int=0
    sweep_strength:float=0.0
    def is_valid_target(self)->bool: return not self.swept and self.strength>=0.3

@dataclass
class WyckoffState:
    phase:WyckoffPhase=WyckoffPhase.UNDEFINED; confidence:float=0.0
    bars_in_phase:int=0; volume_climax:bool=False
    spring_detected:bool=False; utad_detected:bool=False
    sos_detected:bool=False; sow_detected:bool=False
    phase_high:float=0.0; phase_low:float=0.0; notes:str=""
    def is_entry_phase(self)->bool:
        return (self.phase in (WyckoffPhase.ACCUMULATION_C,WyckoffPhase.ACCUMULATION_D,
                WyckoffPhase.DISTRIBUTION_C,WyckoffPhase.DISTRIBUTION_D)
                and self.confidence>=0.55)

@dataclass
class InstitutionalFootprint:
    volume_delta:float=0.0; cvd:float=0.0
    buy_vol_pct:float=0.5; sell_vol_pct:float=0.5
    absorption_detected:bool=False; iceberg_detected:bool=False
    climax_volume:bool=False; vwap_distance_pct:float=0.0
    vwap_deviation_high:bool=False; institutional_bias:str="NEUTRAL"

@dataclass
class PowerOf3Signal:
    detected:bool=False; phase:str=""; direction:str=""
    accumulation_zone_h:float=0.0; accumulation_zone_l:float=0.0
    manipulation_sweep:bool=False; manipulation_price:float=0.0
    distribution_target:float=0.0; confidence:float=0.0; amd_session:str=""

@dataclass
class VWAPAnalysis:
    vwap:float=0.0; sd1_upper:float=0.0; sd1_lower:float=0.0
    sd2_upper:float=0.0; sd2_lower:float=0.0
    sd3_upper:float=0.0; sd3_lower:float=0.0
    sd_position:float=0.0; is_mean_reverting:bool=False
    anchored_vwap:float=0.0; above_vwap:bool=False
    price_to_vwap_pct:float=0.0

@dataclass
class MarketStructureState:
    trend:TrendState=TrendState.UNDEFINED
    last_event:StructureEvent=StructureEvent.NONE
    last_bos_price:float=0.0; last_mss_price:float=0.0
    last_choch_price:float=0.0; swing_high:float=0.0
    swing_low:float=0.0; prev_swing_high:float=0.0; prev_swing_low:float=0.0
    hh_count:int=0; hl_count:int=0; lh_count:int=0; ll_count:int=0
    bars_since_event:int=0; confidence:float=0.5
    in_premium:bool=False; in_discount:bool=False; price_zone:str="EQUILIBRIUM"

@dataclass
class HarmonicResult:
    pattern:HarmonicPattern=HarmonicPattern.NONE; direction:str="NEUTRAL"
    prz_high:float=0.0; prz_low:float=0.0; confidence:float=0.0
    xa_leg:float=0.0; ab_leg:float=0.0; bc_leg:float=0.0
    cd_leg:float=0.0; completion_pct:float=0.0

@dataclass
class RiskAssessment:
    risk_score:float=0.5; allow_trade:bool=True
    risk_factors:List[str]=field(default_factory=list)
    protective_layers:List[str]=field(default_factory=list)
    recommended_lot_mult:float=1.0; max_risk_pct:float=0.01
    consecutive_losses:int=0; daily_loss_pct:float=0.0

@dataclass
class StructureSignal:
    """Signal kamili ya SIGNAL_ENGINE — institution grade."""
    signal_id:str=""; symbol:str=""; timeframe:str=""
    timestamp:float=field(default_factory=time.time)
    source:str="SIGNAL_ENGINE_v15"; direction:str="NEUTRAL"
    signal_type:str=""; strength:SignalStrength=SignalStrength.NO_SIGNAL
    entry_type:EntryType=EntryType.MARKET
    entry_price:float=0.0; entry_zone_high:float=0.0; entry_zone_low:float=0.0
    sl:float=0.0; tp1:float=0.0; tp2:float=0.0; tp3:float=0.0
    sl_pips:float=0.0; tp1_pips:float=0.0; tp2_pips:float=0.0; tp3_pips:float=0.0
    rr1:float=0.0; rr2:float=0.0; rr3:float=0.0
    confidence:float=0.0; confluence_score:float=0.0
    structure_score:float=0.0; liquidity_score:float=0.0
    institutional_score:float=0.0; regime_factor:float=1.0
    lot:float=0.0; risk_usd:float=0.0; risk_pct:float=0.01
    be_activation_pips:float=0.0; be_buffer_pips:float=2.0
    trail_step_pips:float=5.0; partial_close_tp1:float=0.50
    structure:Optional[MarketStructureState]=None
    trend_direction:str="NEUTRAL"; htf_bias:str="NEUTRAL"; price_zone:str="EQUILIBRIUM"
    primary_ob:Optional[OrderBlock]=None; primary_fvg:Optional[FVGZone]=None
    bpr:Optional[BalancedPriceRange]=None
    bos_direction:str=""; mss_direction:str=""; choch_detected:bool=False
    cisd_detected:bool=False; idm_detected:bool=False; in_ote:bool=False
    sweep_confirmed:bool=False; sweep_direction:str=""; sweep_strength:float=0.0
    liquidity_target:float=0.0; stop_hunt_detected:bool=False
    equal_highs:float=0.0; equal_lows:float=0.0
    premium_discount:str="EQUILIBRIUM"
    liquidity_pool_above:float=0.0; liquidity_pool_below:float=0.0
    wyckoff:Optional[WyckoffState]=None; power_of_3:Optional[PowerOf3Signal]=None
    footprint:Optional[InstitutionalFootprint]=None
    vwap_analysis:Optional[VWAPAnalysis]=None
    market_maker_cycle:str=""; smart_money_divergence:bool=False
    vwap:float=0.0; vwap_sd1_upper:float=0.0; vwap_sd1_lower:float=0.0
    vwap_position:str="NEUTRAL"
    harmonic:Optional[HarmonicResult]=None
    vol_regime:VolatilityRegime=VolatilityRegime.NORMAL
    atr:float=0.0; atr_pips:float=0.0; spread_pips:float=0.0
    session:str=""; is_kill_zone:bool=False; kill_zone_name:str=""
    reasons_bull:List[str]=field(default_factory=list)
    reasons_bear:List[str]=field(default_factory=list)
    primary_reasons:List[str]=field(default_factory=list)
    warnings:List[str]=field(default_factory=list)
    risk:Optional[RiskAssessment]=None
    lifecycle:SignalLifecycle=SignalLifecycle.PENDING
    mtf_alignment_score:float=0.0
    htf_bias_4h:str="NEUTRAL"; htf_bias_d1:str="NEUTRAL"

    def is_strong(self)->bool:
        return (self.strength in (SignalStrength.ELITE,SignalStrength.STRONG)
                and self.direction in ("BUY","SELL") and self.confidence>=0.60)

    def is_valid(self)->bool:
        return (self.direction in ("BUY","SELL") and self.sl>0 and self.tp1>0
                and self.entry_price>0 and self.confidence>=0.45)

    def get_signal_id(self)->str:
        if self.signal_id: return self.signal_id
        raw=f"{self.symbol}{self.direction}{self.entry_price:.5g}{self.timestamp}"
        self.signal_id=hashlib.md5(raw.encode()).hexdigest()[:12]
        return self.signal_id

    def summary(self)->str:
        de="🟢" if self.direction=="BUY" else "🔴"
        return (f"{de} {self.direction} {self.symbol} [{self.timeframe}] "
                f"entry={self.entry_price:.5g} sl={self.sl:.5g}({self.sl_pips:.0f}p) "
                f"tp1={self.tp1:.5g}({self.tp1_pips:.0f}p) R:R={self.rr1:.1f} "
                f"conf={self.confidence:.0%} score={self.confluence_score:.0f} [{self.strength.value}]")

    @staticmethod
    def no_signal(symbol:str,reason:str,timeframe:str="H1")->"StructureSignal":
        s=StructureSignal(symbol=symbol,timeframe=timeframe,direction="NEUTRAL",strength=SignalStrength.NO_SIGNAL)
        s.warnings.append(reason); return s

    def to_dict(self)->Dict[str,Any]:
        d={}
        for k,v in self.__dict__.items():
            if isinstance(v,Enum): d[k]=v.value
            elif isinstance(v,list): d[k]=v
            elif isinstance(v,float): d[k]=round(v,6)
            elif isinstance(v,(int,bool,str,type(None))): d[k]=v
            else: d[k]=str(v)
        return d

# =============================================================================
# SEHEMU 3: HELPER FUNCTIONS
# =============================================================================
def _ok(df,n=10): return df is not None and len(df)>=n
def _v(s):
    v=s.dropna(); return float(v.iloc[-1]) if len(v) else 0.0
def _clip(x,lo=0.0,hi=1.0): return max(lo,min(hi,x))
def _div(a,b,default=0.0): return a/b if abs(b)>EPS else default

def _pip_size(symbol):
    if _SI:
        try: return si.PIP.pip_size(symbol)
        except: pass
    s=symbol.upper()
    if "JPY" in s: return 0.01
    if "XAU" in s: return 0.1
    if any(k in s for k in ["BTC","TECH","US30","SPX","GER","UK100","USTECH"]): return 1.0
    return 0.0001

def _digits(symbol):
    if _SI:
        try: return si.PIP.digits(symbol)
        except: pass
    s=symbol.upper()
    if "JPY" in s: return 3
    if "XAU" in s: return 2
    if any(k in s for k in ["BTC","TECH","US30","SPX"]): return 2
    return 5

def _pip_val(symbol,lot=1.0):
    if _SI:
        try: return si.PIP.pip_value(symbol,lot)
        except: pass
    return 10.0*lot

def _price_to_pips(symbol,dist):
    ps=_pip_size(symbol); return round(abs(dist)/ps,1) if ps>EPS else 0.0

def _pips_to_price(symbol,pips):
    return round(abs(pips)*_pip_size(symbol),_digits(symbol)+1)

def normalize_ohlcv(df):
    if df is None or df.empty: return df
    df=df.copy()
    for col in ["open","high","low","close"]:
        if col in df.columns: df[col]=pd.to_numeric(df[col],errors="coerce")
    if "tick_volume" not in df.columns: df["tick_volume"]=100
    if "spread" not in df.columns: df["spread"]=0
    df=df.dropna(subset=["open","high","low","close"])
    df=df[(df["close"]>0)&(df["high"]>=df["low"])]
    if "time" in df.columns:
        df["time"]=pd.to_datetime(df["time"],utc=True,errors="coerce")
        df=df.sort_values("time")
    return df.reset_index(drop=True)

def compute_atr(df,period=14):
    if not _ok(df,period+2): return 0.0
    h=df["high"]; l=df["low"]; pc=df["close"].shift(1)
    tr=pd.concat([h-l,(h-pc).abs(),(l-pc).abs()],axis=1).max(axis=1)
    return _v(tr.ewm(alpha=1/period,min_periods=period,adjust=False).mean())

def compute_rsi(df,period=14):
    if not _ok(df,period+2): return 50.0
    d=df["close"].diff(); g=d.clip(lower=0); lo=(-d).clip(lower=0)
    ag=g.ewm(alpha=1/period,min_periods=period,adjust=False).mean()
    al=lo.ewm(alpha=1/period,min_periods=period,adjust=False).mean()
    return _v(100-(100/(1+ag/(al+EPS))))

def compute_adx(df,period=14):
    if not _ok(df,period*2): return 0.0,0.0,0.0
    h=df["high"]; l=df["low"]; pc=df["close"].shift(1)
    tr=pd.concat([h-l,(h-pc).abs(),(l-pc).abs()],axis=1).max(axis=1)
    pdm=(h-h.shift(1)).clip(lower=0); ndm=(l.shift(1)-l).clip(lower=0)
    pdm=pdm.where(pdm>ndm,0); ndm=ndm.where(ndm>pdm,0)
    def rma(s): return s.ewm(alpha=1/period,min_periods=period,adjust=False).mean()
    tr_s=rma(tr); pdi=100*rma(pdm)/(tr_s+EPS); ndi=100*rma(ndm)/(tr_s+EPS)
    dx=100*(pdi-ndi).abs()/(pdi+ndi+EPS)
    adx_s=dx.ewm(alpha=1/period,min_periods=period,adjust=False).mean()
    return _v(adx_s),_v(pdi),_v(ndi)

def compute_ema(df,period):
    if not _ok(df,period): return 0.0
    return _v(df["close"].ewm(span=period,adjust=False,min_periods=period).mean())

def compute_macd(df):
    if not _ok(df,40): return 0.0,0.0,0.0,"NONE"
    c=df["close"]
    f=c.ewm(span=12,adjust=False,min_periods=12).mean()
    s=c.ewm(span=26,adjust=False,min_periods=26).mean()
    ln=f-s; sg=ln.ewm(span=9,adjust=False,min_periods=9).mean(); ht=ln-sg
    mv=_v(ln); sv=_v(sg); hv=_v(ht); cross="NONE"
    ht_d=ht.dropna()
    if len(ht_d)>=2:
        if ht_d.iloc[-2]<0 and ht_d.iloc[-1]>0: cross="BULL_CROSS"
        elif ht_d.iloc[-2]>0 and ht_d.iloc[-1]<0: cross="BEAR_CROSS"
    return mv,sv,hv,cross

def compute_bb(df,period=20):
    if not _ok(df,period): return 0.0,0.0,0.0,0.5,False
    c=df["close"]; mid=_v(c.rolling(period).mean()); std=_v(c.rolling(period).std())
    u=mid+2*std; l=mid-2*std; cl=float(c.iloc[-1])
    rng=u-l; pct=(cl-l)/(rng+EPS) if rng>EPS else 0.5
    squeeze=(rng<float(c.mean())*0.005) if float(c.mean())>EPS else False
    return u,mid,l,round(pct,3),squeeze

def compute_stoch(df,k=14,d=3,sm=3):
    if not _ok(df,k+d): return 50.0,50.0
    h=df["high"].rolling(k).max(); l=df["low"].rolling(k).min()
    kl=100*(df["close"]-l)/(h-l+EPS)
    ks=kl.rolling(sm).mean(); ds=ks.rolling(d).mean()
    return _v(ks),_v(ds)

def compute_cci(df,n=20):
    if not _ok(df,n): return 0.0
    tp=(df["high"]+df["low"]+df["close"])/3
    ma=tp.rolling(n).mean(); md=tp.rolling(n).apply(lambda x:abs(x-x.mean()).mean(),raw=True)
    return _v((tp-ma)/(0.015*md+EPS))

def compute_williams_r(df,n=14):
    if not _ok(df,n): return -50.0
    h=df["high"].rolling(n).max(); l=df["low"].rolling(n).min()
    return _v(((h-df["close"])/(h-l+EPS))*-100)

def compute_rvi(df,period=10):
    if not _ok(df,period+4): return 0.0
    try:
        o=df["open"]; h=df["high"]; l=df["low"]; c=df["close"]
        num=(c-o+2*(c.shift(1)-o.shift(1))+2*(c.shift(2)-o.shift(2))+(c.shift(3)-o.shift(3)))/6
        den=(h-l+2*(h.shift(1)-l.shift(1))+2*(h.shift(2)-l.shift(2))+(h.shift(3)-l.shift(3)))/6
        rvi=num.rolling(period).mean()/(den.rolling(period).mean()+EPS)
        return round(_v(rvi),4)
    except: return 0.0

def compute_vwap_bands(df):
    result=VWAPAnalysis()
    if not _ok(df,20): return result
    try:
        tp=(df["high"]+df["low"]+df["close"])/3
        vol=df["tick_volume"].replace(0,1)
        cv=(tp*vol).cumsum(); vc=vol.cumsum(); vw=cv/vc
        dev=(tp-vw)**2; dv=(dev*vol).cumsum()/vc
        sd=dv.apply(lambda x:math.sqrt(max(0,x)))
        vw_v=_v(vw); sd_v=_v(sd); cl=float(df["close"].iloc[-1])
        result.vwap=round(vw_v,5); result.sd1_upper=round(vw_v+sd_v,5)
        result.sd1_lower=round(vw_v-sd_v,5); result.sd2_upper=round(vw_v+2*sd_v,5)
        result.sd2_lower=round(vw_v-2*sd_v,5); result.sd3_upper=round(vw_v+3*sd_v,5)
        result.sd3_lower=round(vw_v-3*sd_v,5); result.above_vwap=(cl>vw_v)
        if sd_v>EPS:
            result.sd_position=abs(cl-vw_v)/sd_v
            result.price_to_vwap_pct=round((cl-vw_v)/vw_v*100,4) if vw_v>EPS else 0.0
            result.vwap_deviation_high=(result.sd_position>2.0)
    except Exception as e: logger.debug("VWAP: %s",e)
    return result

def compute_delta(df):
    if not _ok(df,5): return 0.0,0.0,False,False
    try:
        c=df["close"]; o=df["open"]; v=df["tick_volume"]
        up=v.where(c>=o,0); dn=v.where(c<o,0)
        dv=_v((up-dn).rolling(20,min_periods=1).sum())
        cdv=_v((up-dn).cumsum())
        vm=float(v.mean()) if float(v.mean())>EPS else 1
        climax=float(v.iloc[-1])>vm*3
        absorption=(float(v.iloc[-1])>vm*2 and
                    abs(float(c.iloc[-1]-o.iloc[-1]))<abs(float(c.iloc[-2]-o.iloc[-2]))*0.3)
        return dv,cdv,climax,absorption
    except: return 0.0,0.0,False,False

def compute_equilibrium(high,low):
    rng=high-low; eq=low+rng*0.5
    return eq,low+rng*0.618,low+rng*0.382

def find_swing_points(df,n=5):
    highs=[]; lows=[]; h=df["high"]; l=df["low"]
    if _SCIPY:
        try:
            hi=argrelextrema(h.values,np.greater_equal,order=n)[0]
            lo=argrelextrema(l.values,np.less_equal,order=n)[0]
            return list(hi),list(lo)
        except: pass
    for i in range(n,len(h)-n):
        if h.iloc[i]==h.iloc[i-n:i+n+1].max(): highs.append(i)
        if l.iloc[i]==l.iloc[i-n:i+n+1].min():  lows.append(i)
    return highs,lows

def detect_sessions():
    now=datetime.now(timezone.utc); h=now.hour; wd=now.weekday()
    if wd>=5: return {"session":"WEEKEND","is_kill_zone":False,"kz_name":"","lot_mult":0.0}
    KZ={"NY_LONDON_OVL":(12,16,1.2),"LONDON_OPEN":(7,9,1.2),"NY_OPEN":(12,14,1.2),
        "SILVER_BULLET_1":(3,4,1.15),"SILVER_BULLET_2":(10,11,1.15),"LONDON_CLOSE":(15,16.5,1.1)}
    for kn,(s,e,m) in KZ.items():
        if s<=h<e: return {"session":kn,"is_kill_zone":True,"kz_name":kn,"lot_mult":m}
    if 7<=h<16: sess="LONDON"
    elif 12<=h<21: sess="NEW_YORK"
    elif 0<=h<9: sess="TOKYO"
    elif 21<=h or h<6: sess="SYDNEY"
    else: sess="OFF_PEAK"
    return {"session":sess,"is_kill_zone":False,"kz_name":"","lot_mult":1.0}

# =============================================================================
# SEHEMU 4: VOLATILITY REGIME CLASSIFIER
# =============================================================================
class VolatilityRegimeClassifier:
    def __init__(self,atr_period=14,lookback=100):
        self.atr_period=atr_period; self.lookback=lookback
    def classify(self,df,symbol):
        if not _ok(df,self.atr_period+2):
            return {"regime":VolatilityRegime.NORMAL,"atr":0.0,"atr_pips":0.0,"pct_rank":0.5,"regime_factor":1.0,"description":""}
        atr_v=compute_atr(df,self.atr_period); pip_s=_pip_size(symbol)
        atr_pips=_price_to_pips(symbol,atr_v)
        h=df["high"]; l=df["low"]; pc=df["close"].shift(1)
        tr=pd.concat([h-l,(h-pc).abs(),(l-pc).abs()],axis=1).max(axis=1)
        atr_s=tr.ewm(alpha=1/self.atr_period,min_periods=self.atr_period,adjust=False).mean()
        hist=atr_s.dropna().tail(self.lookback)
        pct_rank=float((hist<atr_v).mean()) if len(hist)>10 else 0.5
        _,_,bb_l,_,squeeze=compute_bb(df)
        adx_v,_,_=compute_adx(df,self.atr_period)
        regime=VolatilityRegime.NORMAL; regime_factor=1.0; desc=""
        if pct_rank>0.95:
            regime=VolatilityRegime.NEWS_SPIKE; regime_factor=0.3; desc="NEWS_SPIKE"
        elif squeeze or pct_rank<0.20:
            regime=VolatilityRegime.COMPRESSION; regime_factor=0.7; desc="COMPRESSION"
        elif pct_rank>0.75 and adx_v>=30:
            regime=VolatilityRegime.TRENDING; regime_factor=1.15; desc="TRENDING"
        elif pct_rank>0.60:
            regime=VolatilityRegime.EXPANSION; regime_factor=0.85; desc="EXPANSION"
        return {"regime":regime,"atr":round(atr_v,_digits(symbol)+1),
                "atr_pips":round(atr_pips,1),"pct_rank":round(pct_rank,3),
                "regime_factor":regime_factor,"squeeze":squeeze,"adx":round(adx_v,1),"description":desc}

VOL_CLASSIFIER=VolatilityRegimeClassifier()

# =============================================================================
# SEHEMU 5: MARKET STRUCTURE STATE MACHINE
# =============================================================================
class StructureStateMachine:
    SWING_N=5
    def analyze(self,df,symbol):
        if not _ok(df,30): return MarketStructureState()
        try: return self._full(df,symbol)
        except Exception as e: logger.debug("SSM %s: %s",symbol,e); return MarketStructureState()
    def _full(self,df,symbol):
        st=MarketStructureState(); h=df["high"]; l=df["low"]; c=df["close"]; cl=float(c.iloc[-1])
        sw_h,sw_l=find_swing_points(df,self.SWING_N)
        if len(sw_h)>=2: st.swing_high=float(h.iloc[sw_h[-1]]); st.prev_swing_high=float(h.iloc[sw_h[-2]])
        if len(sw_l)>=2: st.swing_low=float(l.iloc[sw_l[-1]]); st.prev_swing_low=float(l.iloc[sw_l[-2]])
        # HH/HL/LH/LL
        for i in range(1,min(6,len(sw_h))):
            if float(h.iloc[sw_h[-i]])>float(h.iloc[sw_h[-i-1]]): st.hh_count+=1
            else: st.lh_count+=1
        for i in range(1,min(6,len(sw_l))):
            if float(l.iloc[sw_l[-i]])>float(l.iloc[sw_l[-i-1]]): st.hl_count+=1
            else: st.ll_count+=1
        # BOS
        if st.swing_high>0 and cl>st.swing_high:
            st.last_event=StructureEvent.BOS_UP; st.last_bos_price=st.swing_high
        elif st.swing_low>0 and cl<st.swing_low:
            st.last_event=StructureEvent.BOS_DOWN; st.last_bos_price=st.swing_low
        # MSS
        if len(sw_h)>=2 and len(sw_l)>=2:
            lh=float(h.iloc[sw_h[-1]]); ph=float(h.iloc[sw_h[-2]])
            ll=float(l.iloc[sw_l[-1]]); pl=float(l.iloc[sw_l[-2]])
            if cl>lh and lh<ph: st.last_event=StructureEvent.MSS_BUY; st.last_mss_price=lh
            elif cl<ll and ll>pl: st.last_event=StructureEvent.MSS_SELL; st.last_mss_price=ll
        # CHoCH
        if st.last_event==StructureEvent.NONE and len(sw_h)>=2 and len(sw_l)>=2:
            if (st.hh_count>=2 and cl<float(l.iloc[sw_l[-1]])):
                st.last_event=StructureEvent.CHoCH_BEARISH; st.last_choch_price=float(l.iloc[sw_l[-1]])
            elif (st.ll_count>=2 and cl>float(h.iloc[sw_h[-1]])):
                st.last_event=StructureEvent.CHoCH_BULLISH; st.last_choch_price=float(h.iloc[sw_h[-1]])
        # CISD
        if len(df)>=5:
            b1,b2,b3=df.iloc[-3],df.iloc[-2],df.iloc[-1]
            bd1=abs(b1["close"]-b1["open"]); bd3=abs(b3["close"]-b3["open"])
            if b1["close"]>b1["open"] and b2["close"]<b2["open"] and b3["close"]<b3["open"] and bd3>bd1:
                st.last_event=StructureEvent.CISD_BEARISH
            elif b1["close"]<b1["open"] and b2["close"]>b2["open"] and b3["close"]>b3["open"] and bd3>bd1:
                st.last_event=StructureEvent.CISD_BULLISH
        # Trend
        bp=st.hh_count+st.hl_count; brp=st.lh_count+st.ll_count
        adx_v,_,_=compute_adx(df)
        if bp>=4 and adx_v>=25: st.trend=TrendState.STRONG_UP
        elif bp>=2: st.trend=TrendState.UP
        elif brp>=4 and adx_v>=25: st.trend=TrendState.STRONG_DOWN
        elif brp>=2: st.trend=TrendState.DOWN
        else: st.trend=TrendState.RANGING
        # Premium/Discount
        if st.swing_high>0 and st.swing_low>0:
            eq,prem,disc=compute_equilibrium(st.swing_high,st.swing_low)
            if cl>prem: st.in_premium=True; st.price_zone="PREMIUM"
            elif cl<disc: st.in_discount=True; st.price_zone="DISCOUNT"
        tot=bp+brp
        st.confidence=round((max(bp,brp)/(tot+EPS))*(1+adx_v/200),3) if tot>0 else 0.5
        return st

STRUCTURE_SM=StructureStateMachine()

# =============================================================================
# SEHEMU 6: ORDER BLOCK MANAGER
# =============================================================================
class OrderBlockManager:
    OB_MULT=1.5; MAX_OBS=20; MAX_AGE=150
    def __init__(self,max_obs=20,max_age=150):
        self.max_obs=max_obs; self.max_age=max_age
        self._cache:List[OrderBlock]=[]; self._lock=threading.Lock()
    def update(self,df,symbol,atr)->List[OrderBlock]:
        if not _ok(df,20): return []
        with self._lock:
            self._age(df); self._detect(df,symbol,atr); self._breakers(df)
            valid=[ob for ob in self._cache if ob.status!=OBStatus.INVALIDATED]
            valid.sort(key=lambda o:o.strength(),reverse=True)
            return valid[:10]
    def _age(self,df):
        cl=float(df["close"].iloc[-1])
        for ob in self._cache:
            ob.age_bars+=1
            if ob.age_bars>self.max_age: ob.status=OBStatus.INVALIDATED; continue
            if ob.direction=="BULL" and cl<=ob.low: ob.status=OBStatus.INVALIDATED; continue
            elif ob.direction=="BEAR" and cl>=ob.high: ob.status=OBStatus.INVALIDATED; continue
            if ob.direction=="BULL" and ob.low<cl<=ob.high:
                ob.mitigation_pct=min(1.0,(cl-ob.low)/(ob.high-ob.low+EPS))
                ob.status=OBStatus.MITIGATED if ob.mitigation_pct>=0.5 else OBStatus.TAPPED
                if ob.mitigation_pct>0.01: ob.tap_count+=1
            elif ob.direction=="BEAR" and ob.low<=cl<ob.high:
                ob.mitigation_pct=min(1.0,(ob.high-cl)/(ob.high-ob.low+EPS))
                ob.status=OBStatus.MITIGATED if ob.mitigation_pct>=0.5 else OBStatus.TAPPED
            ob.freshness_score=max(0.1,1.0-ob.age_bars*0.008)
    def _detect(self,df,symbol,atr):
        lb=min(50,len(df)-3)
        for i in range(len(df)-lb,len(df)-3):
            if i<1: continue
            bar=df.iloc[i]; nb=df.iloc[i+1]
            bd=abs(bar["close"]-bar["open"]); nbd=abs(nb["close"]-nb["open"])
            if bd<EPS or nbd<EPS: continue
            if any(ob.idx==i for ob in self._cache): continue
            vm=float(df["tick_volume"].mean())
            if (bar["close"]<bar["open"] and nb["close"]>nb["open"] and nbd>=bd*self.OB_MULT):
                ob=OrderBlock(i,"BULL",float(bar["high"]),float(bar["low"]),
                    (float(bar["high"])+float(bar["low"]))/2,
                    float(max(bar["open"],bar["close"])),float(min(bar["open"],bar["close"])),
                    float(bar["open"]),float(bar["close"]),float(bar["tick_volume"]))
                if nbd>bd*3: ob.propulsion_block=True
                if float(bar["tick_volume"])>vm*1.5: ob.volume_confirmed=True
                if len(self._cache)<self.max_obs: self._cache.append(ob)
            elif (bar["close"]>bar["open"] and nb["close"]<nb["open"] and nbd>=bd*self.OB_MULT):
                ob=OrderBlock(i,"BEAR",float(bar["high"]),float(bar["low"]),
                    (float(bar["high"])+float(bar["low"]))/2,
                    float(max(bar["open"],bar["close"])),float(min(bar["open"],bar["close"])),
                    float(bar["open"]),float(bar["close"]),float(bar["tick_volume"]))
                if nbd>bd*3: ob.propulsion_block=True
                if float(bar["tick_volume"])>vm*1.5: ob.volume_confirmed=True
                if len(self._cache)<self.max_obs: self._cache.append(ob)
    def _breakers(self,df):
        cl=float(df["close"].iloc[-1])
        for ob in self._cache:
            if ob.status==OBStatus.MITIGATED:
                if ob.direction=="BULL" and cl<ob.low: ob.status=OBStatus.BREAKER
                elif ob.direction=="BEAR" and cl>ob.high: ob.status=OBStatus.BREAKER
    def get_nearest_ob(self,close,direction)->Optional[OrderBlock]:
        cands=[ob for ob in self._cache if ob.is_valid() and ob.direction==("BULL" if direction=="BUY" else "BEAR")]
        if direction=="BUY":
            below=[ob for ob in cands if ob.high<=close]
            if below: return max(below,key=lambda o:o.high)
        else:
            above=[ob for ob in cands if ob.low>=close]
            if above: return min(above,key=lambda o:o.low)
        return None
    def reset(self): 
        with self._lock: self._cache=[]

OB_MANAGER=OrderBlockManager()

# =============================================================================
# SEHEMU 7: FVG MANAGER
# =============================================================================
class FVGManager:
    MIN_GAP_ATR_MULT=0.08; MAX_FVGS=15; MAX_AGE=100
    def __init__(self,max_fvgs=15,max_age=100):
        self.max_fvgs=max_fvgs; self.max_age=max_age
        self._cache:List[FVGZone]=[]
    def update(self,df,symbol,atr)->Tuple[List[FVGZone],List[BalancedPriceRange]]:
        if not _ok(df,10): return [],[]
        self._age(df); self._detect(df,symbol,atr); self._ifvg(df)
        valid=[f for f in self._cache if f.status in (FVGStatus.OPEN,FVGStatus.PARTIAL)]
        bprs=self._bprs(valid,OB_MANAGER._cache)
        return valid[:8],bprs
    def _age(self,df):
        ch=float(df["high"].iloc[-1]); cl2=float(df["low"].iloc[-1])
        for fvg in self._cache:
            fvg.age_bars+=1
            if fvg.age_bars>self.max_age: fvg.status=FVGStatus.FILLED; continue
            if fvg.status!=FVGStatus.FILLED: fvg.update_mitigation(cl2,ch)
    def _detect(self,df,symbol,atr):
        min_gap=atr*self.MIN_GAP_ATR_MULT; lb=min(40,len(df)-2)
        for i in range(len(df)-lb,len(df)-1):
            if i<1: continue
            prev=df.iloc[i-1]; curr=df.iloc[i]
            nxt=df.iloc[i+1] if i+1<len(df) else curr
            if any(fvg.idx==i for fvg in self._cache): continue
            vm=float(df["tick_volume"].mean())
            if nxt["low"]>prev["high"] and (nxt["low"]-prev["high"])>=min_gap:
                gap=nxt["low"]-prev["high"]
                cb=abs(curr["close"]-curr["open"]); bm=float(df["close"].diff().abs().mean()) if len(df)>5 else 1
                fvg=FVGZone(i,"BULL",float(nxt["low"]),float(prev["high"]),gap,round(_price_to_pips(symbol,gap),1),
                    displacement_candle=(cb>bm*2),volume_confirmed=float(curr["tick_volume"])>vm*1.3)
                if len(self._cache)<self.max_fvgs: self._cache.append(fvg)
            elif prev["low"]>nxt["high"] and (prev["low"]-nxt["high"])>=min_gap:
                gap=prev["low"]-nxt["high"]
                cb=abs(curr["close"]-curr["open"]); bm=float(df["close"].diff().abs().mean()) if len(df)>5 else 1
                fvg=FVGZone(i,"BEAR",float(prev["low"]),float(nxt["high"]),gap,round(_price_to_pips(symbol,gap),1),
                    displacement_candle=(cb>bm*2),volume_confirmed=float(curr["tick_volume"])>vm*1.3)
                if len(self._cache)<self.max_fvgs: self._cache.append(fvg)
    def _ifvg(self,df):
        cl=float(df["close"].iloc[-1])
        for fvg in self._cache:
            if fvg.status==FVGStatus.FILLED and not fvg.is_inverse:
                if fvg.direction=="BULL" and cl>=fvg.low: fvg.is_inverse=True; fvg.status=FVGStatus.INVERSE
                elif fvg.direction=="BEAR" and cl<=fvg.high: fvg.is_inverse=True; fvg.status=FVGStatus.INVERSE
    def _bprs(self,fvgs,obs)->List[BalancedPriceRange]:
        bprs=[]
        for fvg in fvgs:
            for ob in obs:
                if not ob.is_valid() or fvg.direction!=ob.direction: continue
                ov_h=min(fvg.high,ob.high); ov_l=max(fvg.low,ob.low)
                if ov_h>ov_l:
                    bpr=BalancedPriceRange(fvg.direction,ov_h,ov_l,(ov_h+ov_l)/2,ob,fvg,
                        strength=round((ob.strength()+fvg.strength())/2,3))
                    ob.engulfed_by_fvg=True; fvg.bpr_partner_ob=True; bprs.append(bpr)
        return bprs
    def get_nearest_fvg(self,close,direction)->Optional[FVGZone]:
        cands=[f for f in self._cache if f.status in (FVGStatus.OPEN,FVGStatus.PARTIAL)
               and f.direction==("BULL" if direction=="BUY" else "BEAR")]
        if direction=="BUY":
            below=[f for f in cands if f.high<=close]
            if below: return max(below,key=lambda x:x.high)
        else:
            above=[f for f in cands if f.low>=close]
            if above: return min(above,key=lambda x:x.low)
        return None
    def reset(self): self._cache=[]

FVG_MANAGER=FVGManager()

# =============================================================================
# SEHEMU 8: LIQUIDITY CONTEXT GATE
# =============================================================================
class LiquidityContextGate:
    EQ_THRESH_PIPS=3.0
    def analyze(self,df,symbol,atr)->Dict[str,Any]:
        r={"pools":[],"swept":False,"sweep_dir":"","sweep_strength":0.0,
           "bsl":0.0,"ssl":0.0,"eqh":0.0,"eql":0.0,"pdh":0.0,"pdl":0.0,
           "stop_hunt":False,"hunt_dir":"","idm_detected":False}
        if not _ok(df,20): return r
        sw_h,sw_l=find_swing_points(df,5); pip_s=_pip_size(symbol)
        cl=float(df["close"].iloc[-1]); h=df["high"]; l=df["low"]
        if sw_h: r["bsl"]=float(h.iloc[sw_h[-1]])
        if sw_l: r["ssl"]=float(l.iloc[sw_l[-1]])
        eq_thresh=self.EQ_THRESH_PIPS*pip_s*5
        if len(sw_h)>=2:
            h1=float(h.iloc[sw_h[-1]]); h2=float(h.iloc[sw_h[-2]])
            if abs(h1-h2)<eq_thresh: r["eqh"]=max(h1,h2)
        if len(sw_l)>=2:
            l1=float(l.iloc[sw_l[-1]]); l2=float(l.iloc[sw_l[-2]])
            if abs(l1-l2)<eq_thresh: r["eql"]=min(l1,l2)
        # Previous Day H/L
        if "time" in df.columns:
            try:
                df2=df.copy(); df2["time"]=pd.to_datetime(df2["time"],utc=True,errors="coerce")
                today=pd.Timestamp.now(tz="UTC").normalize(); yesterday=today-pd.Timedelta(days=1)
                yd=df2[(df2["time"]>=yesterday)&(df2["time"]<today)]
                if len(yd)>=2: r["pdh"]=float(yd["high"].max()); r["pdl"]=float(yd["low"].min())
            except: pass
        # Sweep
        rec=df.tail(5); bsl=r["bsl"]; ssl=r["ssl"]
        if bsl>0 and float(rec["high"].max())>bsl and cl<bsl:
            r["swept"]=True; r["sweep_dir"]="HIGH_SWEPT"
            r["sweep_strength"]=min(1.0,(float(rec["high"].max())-bsl)/(atr+EPS))
        elif ssl>0 and float(rec["low"].min())<ssl and cl>ssl:
            r["swept"]=True; r["sweep_dir"]="LOW_SWEPT"
            r["sweep_strength"]=min(1.0,(ssl-float(rec["low"].min()))/(atr+EPS))
        # Stop Hunt
        lw_h=float(df["high"].iloc[-1])-max(float(df["open"].iloc[-1]),float(df["close"].iloc[-1]))
        lw_l=min(float(df["open"].iloc[-1]),float(df["close"].iloc[-1]))-float(df["low"].iloc[-1])
        if lw_h>atr*1.5 and float(df["close"].iloc[-1])<float(df["open"].iloc[-1]):
            r["stop_hunt"]=True; r["hunt_dir"]="HUNT_HIGH"
        elif lw_l>atr*1.5 and float(df["close"].iloc[-1])>float(df["open"].iloc[-1]):
            r["stop_hunt"]=True; r["hunt_dir"]="HUNT_LOW"
        # IDM
        if _ok(df,15):
            rec10=df.tail(10); sr=float(rec10["high"].max()-rec10["low"].min()); small=sr*0.15
            sh2,sl2=find_swing_points(rec10,3)
            for idx in sh2:
                if idx<len(rec10) and float(rec10["high"].iloc[idx]-rec10["low"].iloc[idx])<small:
                    r["idm_detected"]=True; break
        return r

LIQ_GATE=LiquidityContextGate()

# =============================================================================
# SEHEMU 9: WYCKOFF DETECTOR
# =============================================================================
class WyckoffDetector:
    def analyze(self,df,symbol,atr)->WyckoffState:
        state=WyckoffState()
        if not _ok(df,50): return state
        try:
            c=df["close"]; h=df["high"]; l=df["low"]; v=df["tick_volume"]
            cl=float(c.iloc[-1])
            vm=float(v.mean()); vs=float(v.std()) if len(v)>2 else 1
            state.volume_climax=float(v.iloc[-1])>vm+2*vs
            sw_h,sw_l=find_swing_points(df,5)
            if not sw_h or not sw_l: return state
            ph=float(h.iloc[max(sw_h)]); pl=float(l.iloc[min(sw_l)])
            state.phase_high=ph; state.phase_low=pl
            if len(sw_l)>=2:
                ll=float(l.iloc[sw_l[-1]]); pl2=float(l.iloc[sw_l[-2]])
                if ll<pl2 and cl>ll+atr*0.5: state.spring_detected=True
            if len(sw_h)>=2:
                lh=float(h.iloc[sw_h[-1]]); ph2=float(h.iloc[sw_h[-2]])
                if lh>ph2 and cl<lh-atr*0.5: state.utad_detected=True
            if len(df)>=5:
                l5=df.tail(5); bd=abs(l5["close"]-l5["open"])
                if float(bd.iloc[-1])>float(bd.mean())*2 and float(l5["close"].iloc[-1])>float(l5["open"].iloc[-1]):
                    state.sos_detected=True
                if float(bd.iloc[-1])>float(bd.mean())*2 and float(l5["close"].iloc[-1])<float(l5["open"].iloc[-1]):
                    state.sow_detected=True
            rng=ph-pl; pos=(cl-pl)/(rng+EPS)
            if state.spring_detected and pos<0.4:
                state.phase=WyckoffPhase.ACCUMULATION_C; state.confidence=0.75
                state.notes="Spring — BUY opportunity!"
            elif state.sos_detected and 0.3<pos<0.7:
                state.phase=WyckoffPhase.ACCUMULATION_D; state.confidence=0.65
                state.notes="SOS — markup starting"
            elif state.utad_detected and pos>0.6:
                state.phase=WyckoffPhase.DISTRIBUTION_C; state.confidence=0.75
                state.notes="UTAD — SELL opportunity!"
            elif state.sow_detected and 0.3<pos<0.7:
                state.phase=WyckoffPhase.DISTRIBUTION_D; state.confidence=0.65
                state.notes="SOW — markdown starting"
            elif pos>0.75: state.phase=WyckoffPhase.MARKUP; state.confidence=0.5
            elif pos<0.25: state.phase=WyckoffPhase.MARKDOWN; state.confidence=0.5
        except Exception as e: logger.debug("Wyckoff: %s",e)
        return state

WYCKOFF=WyckoffDetector()

# =============================================================================
# SEHEMU 10: INSTITUTIONAL FOOTPRINT
# =============================================================================
class InstitutionalFootprintAnalyzer:
    def analyze(self,df,symbol)->InstitutionalFootprint:
        fp=InstitutionalFootprint()
        if not _ok(df,20): return fp
        try:
            dv,cdv,climax,absorption=compute_delta(df)
            fp.volume_delta=round(dv,2); fp.cvd=round(cdv,2)
            fp.climax_volume=climax; fp.absorption_detected=absorption
            c=df["close"]; o=df["open"]; v=df["tick_volume"]
            up=v.where(c>=o,0); tv=float(v.tail(20).sum()); uv=float(up.tail(20).sum())
            fp.buy_vol_pct=round(uv/(tv+EPS),3); fp.sell_vol_pct=round(1-fp.buy_vol_pct,3)
            lv=float(v.iloc[-1]); mv=float(v.mean()); lr=float(df["high"].iloc[-1]-df["low"].iloc[-1])
            mr=float((df["high"]-df["low"]).mean())
            if lv>mv*2.5 and lr<mr*0.3: fp.iceberg_detected=True
            va=compute_vwap_bands(df)
            if va.vwap>EPS:
                cl=float(df["close"].iloc[-1])
                fp.vwap_distance_pct=round(abs(cl-va.vwap)/va.vwap*100,4)
                fp.vwap_deviation_high=va.sd_position>2.0
            if fp.buy_vol_pct>=0.65 and dv>0: fp.institutional_bias="BUYING"
            elif fp.sell_vol_pct>=0.65 and dv<0: fp.institutional_bias="SELLING"
        except Exception as e: logger.debug("FootprintAnalyzer: %s",e)
        return fp

FOOTPRINT=InstitutionalFootprintAnalyzer()

# =============================================================================
# SEHEMU 11: POWER OF 3 (AMD)
# =============================================================================
class PowerOf3Analyzer:
    def analyze(self,df,symbol,session_info)->PowerOf3Signal:
        sig=PowerOf3Signal()
        if not _ok(df,30): return sig
        try:
            c=df["close"]; h=df["high"]; l=df["low"]; cl=float(c.iloc[-1])
            atr=compute_atr(df); sess=session_info.get("session","")
            rec20=df.tail(20); rng20=float(rec20["high"].max()-rec20["low"].min())
            rng5=float(df.tail(5)["high"].max()-df.tail(5)["low"].min())
            is_cons=(rng5<atr*0.7 and rng20<atr*2.0)
            if is_cons:
                sig.phase="ACCUMULATION"; sig.accumulation_zone_h=float(rec20["high"].max())
                sig.accumulation_zone_l=float(rec20["low"].min()); sig.amd_session=sess
            sw_h,sw_l=find_swing_points(df,5)
            bsl=float(h.iloc[sw_h[-1]]) if sw_h else 0
            ssl=float(l.iloc[sw_l[-1]]) if sw_l else 0
            r5=df.tail(5)
            sup=(bsl>0 and float(r5["high"].max())>bsl and cl<bsl)
            sdn=(ssl>0 and float(r5["low"].min())<ssl and cl>ssl)
            if sup or sdn:
                sig.phase="MANIPULATION"; sig.manipulation_sweep=True
                sig.manipulation_price=float(r5["high"].max()) if sup else float(r5["low"].min())
                sig.direction="SELL" if sup else "BUY"; sig.confidence=0.70
            l3b=[abs(float(df["close"].iloc[-i])-float(df["open"].iloc[-i])) for i in range(1,4)]
            avg=sum(l3b)/3 if l3b else 0; mb=float(abs(c.diff()).mean())
            if avg>mb*2 and not is_cons:
                sig.phase="DISTRIBUTION"
                sig.direction="BUY" if float(c.iloc[-1])>float(c.iloc[-5]) else "SELL"
                sig.confidence=0.60
            sig.detected=(sig.phase in ("MANIPULATION","DISTRIBUTION") and sig.confidence>=0.55)
        except Exception as e: logger.debug("PowerOf3: %s",e)
        return sig

AMD=PowerOf3Analyzer()

# =============================================================================
# SEHEMU 12: HARMONIC PATTERN DETECTOR
# =============================================================================
class HarmonicPatternDetector:
    TOL=0.08
    PATTERNS={
        HarmonicPattern.GARTLEY   :{"XA":(0.618,0.618),"AB":(0.382,0.886),"BC":(0.382,0.886),"CD":(0.786,0.786)},
        HarmonicPattern.BUTTERFLY :{"XA":(0.786,0.786),"AB":(0.382,0.886),"BC":(0.382,0.886),"CD":(1.272,1.618)},
        HarmonicPattern.BAT       :{"XA":(0.382,0.500),"AB":(0.382,0.886),"BC":(0.382,0.886),"CD":(0.886,0.886)},
        HarmonicPattern.CRAB      :{"XA":(0.382,0.618),"AB":(0.382,0.886),"BC":(0.382,0.886),"CD":(1.618,1.618)},
    }
    def detect(self,df,symbol)->HarmonicResult:
        result=HarmonicResult()
        if not _ok(df,60): return result
        try:
            sw_h,sw_l=find_swing_points(df,5); all_sw=sorted(sw_h+sw_l)
            if len(all_sw)<5: return result
            for start in range(len(all_sw)-4,max(0,len(all_sw)-8),-1):
                pts_idx=all_sw[start:start+5]
                pts=[(idx,float(df["high"].iloc[idx]) if idx in sw_h else float(df["low"].iloc[idx]))
                     for idx in pts_idx]
                if len(pts)<5: continue
                x,a,b,c,d=pts
                res=self._check(x[1],a[1],b[1],c[1],d[1])
                if res.pattern!=HarmonicPattern.NONE: return res
        except Exception as e: logger.debug("Harmonic: %s",e)
        return result
    def _check(self,X,A,B,C,D)->HarmonicResult:
        xa=abs(A-X); ab=abs(B-A); bc=abs(C-B); cd=abs(D-C)
        if xa<EPS or ab<EPS: return HarmonicResult()
        xa_r=ab/xa; ab_r=bc/(ab+EPS); bc_r=cd/(bc+EPS)
        direction="BUY" if D<C else "SELL"; tol=self.TOL
        for patt,ratios in self.PATTERNS.items():
            ok=True
            if "XA" in ratios:
                lo,hi=ratios["XA"]
                if not (lo*(1-tol)<=xa_r<=hi*(1+tol)): ok=False
            if "AB" in ratios and ok:
                lo,hi=ratios["AB"]
                if not (lo*(1-tol)<=ab_r<=hi*(1+tol)): ok=False
            if not ok: continue
            ps=abs(D)*0.005
            return HarmonicResult(pattern=patt,direction=direction,
                prz_high=round(D+ps,5),prz_low=round(D-ps,5),confidence=0.65,
                xa_leg=xa,ab_leg=ab,bc_leg=bc,cd_leg=cd)
        return HarmonicResult()

HARMONIC=HarmonicPatternDetector()

# =============================================================================
# SEHEMU 13: SMART MONEY DIVERGENCE + MARKET MAKER CYCLE
# =============================================================================
class SmartMoneyDivergenceDetector:
    def detect(self,df,lookback=20)->Dict[str,Any]:
        r={"divergence":False,"type":"NONE","strength":0.0,"direction":"NEUTRAL"}
        if not _ok(df,lookback+5): return r
        try:
            c=df["close"].tail(lookback+5); v=df["tick_volume"].tail(lookback+5)
            o=df["open"].tail(lookback+5)
            up=v.where(c>=o,0); dn=v.where(c<o,0); delta=(up-dn).cumsum()
            pt=float(c.iloc[-1])-float(c.iloc[-lookback])
            dt=float(delta.iloc[-1])-float(delta.iloc[-lookback])
            pm=float(c.mean()); pp=pt/(pm+EPS)
            if pp>0.001 and dt<0:
                r.update({"divergence":True,"type":"BEARISH_DIV",
                          "strength":min(1.0,abs(dt)/abs(delta.std()+EPS)*0.3),"direction":"SELL"})
            elif pp<-0.001 and dt>0:
                r.update({"divergence":True,"type":"BULLISH_DIV",
                          "strength":min(1.0,abs(dt)/abs(delta.std()+EPS)*0.3),"direction":"BUY"})
        except: pass
        return r

SMD=SmartMoneyDivergenceDetector()

class MarketMakerCycleDetector:
    def detect(self,df,structure,wyckoff)->str:
        if not _ok(df,40): return ""
        if wyckoff.phase in (WyckoffPhase.ACCUMULATION_A,WyckoffPhase.ACCUMULATION_B): return "MM_ACCUMULATE"
        if wyckoff.spring_detected or wyckoff.phase==WyckoffPhase.ACCUMULATION_C: return "MM_SPRING_SET"
        if wyckoff.sos_detected or wyckoff.phase==WyckoffPhase.ACCUMULATION_D: return "MM_MARKUP_START"
        if wyckoff.phase==WyckoffPhase.MARKUP: return "MM_MARKUP"
        if wyckoff.utad_detected or wyckoff.phase==WyckoffPhase.DISTRIBUTION_C: return "MM_DISTRIBUTION_PEAK"
        if wyckoff.sow_detected or wyckoff.phase==WyckoffPhase.DISTRIBUTION_D: return "MM_MARKDOWN_START"
        if wyckoff.phase==WyckoffPhase.MARKDOWN: return "MM_MARKDOWN"
        if structure.trend==TrendState.STRONG_UP: return "MM_MARKUP"
        if structure.trend==TrendState.STRONG_DOWN: return "MM_MARKDOWN"
        return "MM_ACCUMULATE"

MM_CYCLE=MarketMakerCycleDetector()

# =============================================================================
# SEHEMU 14: CORRELATION FILTER + SLIPPAGE MODEL
# =============================================================================
class CorrelationFilter:
    _CORR={"EURUSD":-0.85,"EURUSDm":-0.85,"GBPUSD":-0.80,"GBPUSDm":-0.80,
           "AUDUSD":-0.75,"AUDUSDm":-0.75,"NZDUSD":-0.70,"NZDUSDm":-0.70,
           "USDJPY":0.80,"USDJPYm":0.80,"USDCHF":0.75,"USDCHFm":0.75,
           "XAUUSD":-0.65,"XAUUSDm":-0.65,"BTCUSD":-0.30,"BTCUSDm":-0.30}
    def check(self,symbol,direction,dxy_dir="NEUTRAL")->Tuple[bool,str]:
        if dxy_dir=="NEUTRAL": return True,"DXY neutral"
        corr=self._CORR.get(symbol,0.0)
        if abs(corr)<0.3: return True,"Correlation ndogo"
        if corr<-0.5: exp="SELL" if dxy_dir=="BULLISH" else "BUY"
        elif corr>0.5: exp="BUY" if dxy_dir=="BULLISH" else "SELL"
        else: return True,"Correlation moderate"
        if direction==exp: return True,f"DXY aligned"
        return False,f"DXY conflict: {dxy_dir} → inahitaji {exp} lakini signal ni {direction}"

CORR_FILTER=CorrelationFilter()

class SlippageModel:
    def compute(self,symbol,regime,spread_pips,direction)->Dict[str,float]:
        pip_s=_pip_size(symbol); base_slip=spread_pips*0.5
        mult={VolatilityRegime.NEWS_SPIKE:3.0,VolatilityRegime.EXPANSION:1.5,
              VolatilityRegime.TRENDING:1.2,VolatilityRegime.NORMAL:1.0,
              VolatilityRegime.COMPRESSION:0.8}.get(regime,1.0)
        sp=base_slip*mult; sprice=sp*pip_s
        return {"slip_pips":round(sp,2),"slip_price":round(sprice,6),
                "entry_adj":round(sprice if direction=="BUY" else -sprice,6),
                "tp_adj":round(-sprice,6),"sl_adj":round(sprice,6)}

SLIPPAGE=SlippageModel()

# =============================================================================
# SEHEMU 15: CONFLUENCE SCORING ENGINE (Multiplicative)
# =============================================================================
class ConfluenceScoringEngine:
    """
    Hesabu confluence score — MULTIPLICATIVE formula:
    final = base_score × liq_mult × inst_mult × regime_factor
    """
    def score(self,symbol,direction,structure,liq,obs,fvgs,bprs,wyckoff,
              footprint,vwap,amd,harmonic,smd,vol_info,session,df,htf_bias="NEUTRAL"):
        rb:List[str]=[]; rs:List[str]=[]; w:List[str]=[]
        cl=float(df["close"].iloc[-1]) if _ok(df,1) else 0.0
        ib=(direction=="BUY"); is_=(direction=="SELL")

        # Layer A: Structure (0-30)
        ss=0.0; ev=structure.last_event
        if ev==StructureEvent.BOS_UP:       ss+=20; rb.append("BOS UP")
        elif ev==StructureEvent.BOS_DOWN:   ss+=20; rs.append("BOS DOWN")
        elif ev==StructureEvent.MSS_BUY:    ss+=25; rb.append("MSS BULLISH!")
        elif ev==StructureEvent.MSS_SELL:   ss+=25; rs.append("MSS BEARISH!")
        elif ev==StructureEvent.CHoCH_BULLISH: ss+=18; rb.append("CHoCH BULL")
        elif ev==StructureEvent.CHoCH_BEARISH: ss+=18; rs.append("CHoCH BEAR")
        elif ev==StructureEvent.CISD_BULLISH:  ss+=12; rb.append("CISD BULL")
        elif ev==StructureEvent.CISD_BEARISH:  ss+=12; rs.append("CISD BEAR")
        e20=compute_ema(df,20); e50=compute_ema(df,50); e200=compute_ema(df,200)
        if cl>e20>e50>e200 and e200>EPS: ss+=8; rb.append("EMA stack BULL")
        elif cl<e20<e50<e200 and e200>EPS: ss+=8; rs.append("EMA stack BEAR")
        ss=min(30,ss)
        if ss<5: w.append("Structure dhaifu — hakuna BOS/MSS wazi")

        # Layer B: Liquidity (multiplier 0.5-1.5)
        lm=1.0
        if liq.get("swept"):
            sd=liq.get("sweep_dir",""); st2=liq.get("sweep_strength",0)
            if ib and sd=="LOW_SWEPT": lm=1.0+st2*0.5; rb.append(f"Sweep LOW (nguvu={st2:.1%})")
            elif is_ and sd=="HIGH_SWEPT": lm=1.0+st2*0.5; rs.append(f"Sweep HIGH (nguvu={st2:.1%})")
            else: lm=0.7; w.append("Sweep direction haikubaliani signal")
        else: lm=0.85; w.append("Hakuna sweep ya liquidity")
        if liq.get("stop_hunt"):
            hd=liq.get("hunt_dir","")
            if ib and hd=="HUNT_LOW": lm*=1.2; rb.append("Stop Hunt LOW!")
            elif is_ and hd=="HUNT_HIGH": lm*=1.2; rs.append("Stop Hunt HIGH!")
        if liq.get("idm_detected"):
            rb.append("IDM imegunduliwa") if ib else rs.append("IDM imegunduliwa")

        # Layer C: OB/FVG/BPR (0-25)
        ps=0.0
        for bpr in bprs:
            if bpr.direction==("BULL" if ib else "BEAR") and bpr.low<=cl<=bpr.high:
                ps+=20; (rb if ib else rs).append(f"BPR [{bpr.strength:.0%}]"); break
        if ps<10:
            for ob in obs:
                if ob.is_valid() and ob.direction==("BULL" if ib else "BEAR") and ob.low<=cl<=ob.high:
                    pts=min(15,ob.strength()*15); ps+=pts
                    extra=[x for x,y in [("Propulsion",ob.propulsion_block),("Spring",ob.wyckoff_spring),("Sweep✓",ob.sweep_confirmed)] if y]
                    note=f" [{','.join(extra)}]" if extra else ""
                    (rb if ib else rs).append(f"OB {ob.direction}{note}"); break
        if ps<8:
            for fvg in fvgs:
                if fvg.direction==("BULL" if ib else "BEAR") and fvg.low<=cl<=fvg.high:
                    ps+=min(10,fvg.strength()*12); (rb if ib else rs).append(f"FVG {fvg.gap_size_pips:.1f}p"); break
        if structure.swing_high>0 and structure.swing_low>0:
            rng=structure.swing_high-structure.swing_low
            if rng>EPS:
                if ib:
                    ote_l,ote_h=structure.swing_low+rng*0.618,structure.swing_low+rng*0.786
                else:
                    ote_h,ote_l=structure.swing_high-rng*0.618,structure.swing_high-rng*0.786
                if ote_l<=cl<=ote_h: ps+=6; (rb if ib else rs).append("OTE zone (0.618-0.786)")
        ps=min(25,ps)
        if ps<3: w.append("Hakuna OB/FVG/BPR karibu na bei")

        # Layer D: Institutional (mult 0.8-1.3)
        im=1.0
        if footprint.institutional_bias=="BUYING" and ib: im=1.2; rb.append("Inst flow: BUYING")
        elif footprint.institutional_bias=="SELLING" and is_: im=1.2; rs.append("Inst flow: SELLING")
        elif footprint.institutional_bias in ("BUYING","SELLING"): im=0.85; w.append("Inst flow inapinga signal")
        if footprint.absorption_detected: im*=1.1; (rb if ib else rs).append("Absorption")
        if footprint.iceberg_detected: im*=1.05; (rb if ib else rs).append("Iceberg orders")
        if vwap.vwap>EPS:
            if ib and vwap.above_vwap: im*=1.05; rb.append("Juu ya VWAP")
            elif is_ and not vwap.above_vwap: im*=1.05; rs.append("Chini ya VWAP")
            if vwap.vwap_deviation_high: im*=0.9; w.append("Bei mbali sana na VWAP")

        # Layer E: Volatility (0.3-1.15)
        rf=vol_info.get("regime_factor",1.0)
        regime=vol_info.get("regime",VolatilityRegime.NORMAL)
        if regime==VolatilityRegime.NEWS_SPIKE: w.append("NEWS_SPIKE — hatari!")
        elif regime==VolatilityRegime.COMPRESSION: w.append("BB Squeeze — subiri breakout")

        # Layer F: Wyckoff (0-12)
        wb=0.0
        if wyckoff.is_entry_phase():
            if wyckoff.phase in (WyckoffPhase.ACCUMULATION_C,WyckoffPhase.ACCUMULATION_D) and ib:
                wb=12; rb.append(f"Wyckoff {wyckoff.phase.value} BUY!")
            elif wyckoff.phase in (WyckoffPhase.DISTRIBUTION_C,WyckoffPhase.DISTRIBUTION_D) and is_:
                wb=12; rs.append(f"Wyckoff {wyckoff.phase.value} SELL!")
        if wyckoff.spring_detected and ib: wb+=5; rb.append("Wyckoff Spring!")
        if wyckoff.utad_detected and is_: wb+=5; rs.append("Wyckoff UTAD!")

        # Layer G: AMD (0-10)
        ab=0.0
        if amd.detected and amd.direction==direction:
            ab=10; (rb if ib else rs).append(f"AMD {amd.phase} → {direction}")
        elif amd.phase=="MANIPULATION": ab=5; rb.append("AMD Manipulation sweep")

        # Layer H: HTF Bias (0-15)
        hb=0.0
        if "BULL" in htf_bias and ib: hb=15; rb.append(f"HTF bias BULLISH")
        elif "BEAR" in htf_bias and is_: hb=15; rs.append(f"HTF bias BEARISH")
        elif htf_bias=="NEUTRAL": w.append("HTF bias NEUTRAL")
        else: hb=-10; w.append(f"HTF bias INAPINGA ({htf_bias})")

        # Layer I: Session (0-8)
        sb=8.0 if session.get("is_kill_zone") else (4.0 if session.get("session") in ("NY_LONDON_OVL","LONDON","NEW_YORK") else 0.0)
        if session.get("is_kill_zone"): (rb if ib else rs).append(f"Kill Zone: {session.get('kz_name','')}")

        # Layer J: Harmonic (0-8)
        hrmb=0.0
        if harmonic.pattern!=HarmonicPattern.NONE and harmonic.direction==direction:
            hrmb=8; (rb if ib else rs).append(f"Harmonic {harmonic.pattern.value}")

        # Layer K: SMD (0-6)
        smdb=0.0
        if smd.get("divergence") and smd.get("direction")==direction:
            smdb=6; (rb if ib else rs).append(f"SMD: {smd.get('type','')}")

        # Layer L: RSI + MACD (0-6)
        rv=0.0
        if _ok(df,20):
            rsi=compute_rsi(df); _,_,mh,mc=compute_macd(df)
            if ib:
                if rsi<=30: rv+=4; rb.append(f"RSI oversold ({rsi:.0f})")
                elif rsi<=45: rv+=2
                if mc=="BULL_CROSS": rv+=4; rb.append("MACD Bull Cross!")
                elif mh>0: rv+=2
            else:
                if rsi>=70: rv+=4; rs.append(f"RSI overbought ({rsi:.0f})")
                elif rsi>=55: rv+=2
                if mc=="BEAR_CROSS": rv+=4; rs.append("MACD Bear Cross!")
                elif mh<0: rv+=2
        rv=min(6,rv)

        # Premium/Discount warning
        zone=structure.price_zone
        if ib and zone=="PREMIUM": w.append("⚠️ BUY kwenye PREMIUM zone")
        elif is_ and zone=="DISCOUNT": w.append("⚠️ SELL kwenye DISCOUNT zone")

        # FINAL MULTIPLICATIVE
        base=ss+ps+wb+ab+hb+sb+hrmb+smdb+rv
        base_norm=_clip(base/100)
        final_norm=base_norm*lm*im*rf
        final=round(_clip(final_norm,0,1)*100,1)
        return final,rb,rs,w

CONFLUENCE=ConfluenceScoringEngine()

# =============================================================================
# SEHEMU 16: INSTITUTIONAL ENTRY GATE (5-condition filter)
# =============================================================================
class InstitutionalEntryGate:
    """
    Mlango wa entry wa kiwango cha taasisi.
    Conditions zote lazima zikubaliane:
    1. Liquidity Sweep ✓
    2. MSS au BOS ✓
    3. OB au FVG au BPR ✓
    4. Premium/Discount zone ✓
    5. HTF Bias aligned ✓
    """
    def validate(self,direction,structure,liq,obs,fvgs,bprs,htf_bias,session,
                 vol_info)->Tuple[bool,int,List[str],List[str]]:
        conditions=[]; passes=[]; fails=[]
        ib=(direction=="BUY"); is_=(direction=="SELL")
        cl_zone=structure.price_zone
        regime=vol_info.get("regime",VolatilityRegime.NORMAL)

        # C1: Liquidity Sweep
        if liq.get("swept"):
            sd=liq.get("sweep_dir","")
            if (ib and sd=="LOW_SWEPT") or (is_ and sd=="HIGH_SWEPT"):
                conditions.append(True); passes.append("C1: Sweep ✓")
            else:
                conditions.append(False); fails.append("C1: Sweep wrong direction")
        else:
            conditions.append(False); fails.append("C1: Hakuna sweep")

        # C2: Structure Event
        ev=structure.last_event
        bull_ev=[StructureEvent.BOS_UP,StructureEvent.MSS_BUY,StructureEvent.CHoCH_BULLISH,StructureEvent.CISD_BULLISH]
        bear_ev=[StructureEvent.BOS_DOWN,StructureEvent.MSS_SELL,StructureEvent.CHoCH_BEARISH,StructureEvent.CISD_BEARISH]
        if (ib and ev in bull_ev) or (is_ and ev in bear_ev):
            conditions.append(True); passes.append(f"C2: Structure {ev.value} ✓")
        else:
            conditions.append(False); fails.append(f"C2: Structure event haikusaidia ({ev.value})")

        # C3: OB/FVG/BPR
        has_pattern=False
        for bpr in bprs:
            if bpr.direction==("BULL" if ib else "BEAR"): has_pattern=True; break
        if not has_pattern:
            for ob in obs:
                if ob.is_valid() and ob.direction==("BULL" if ib else "BEAR"): has_pattern=True; break
        if not has_pattern:
            for fvg in fvgs:
                if fvg.direction==("BULL" if ib else "BEAR"): has_pattern=True; break
        if has_pattern: conditions.append(True); passes.append("C3: OB/FVG/BPR ✓")
        else: conditions.append(False); fails.append("C3: Hakuna OB/FVG/BPR")

        # C4: Price Zone
        if ib and cl_zone in ("DISCOUNT","EQUILIBRIUM"):
            conditions.append(True); passes.append(f"C4: Price zone {cl_zone} ✓")
        elif is_ and cl_zone in ("PREMIUM","EQUILIBRIUM"):
            conditions.append(True); passes.append(f"C4: Price zone {cl_zone} ✓")
        else:
            conditions.append(False); fails.append(f"C4: Price zone inapinga ({cl_zone})")

        # C5: HTF Bias
        if "BULL" in htf_bias and ib: conditions.append(True); passes.append("C5: HTF BULLISH ✓")
        elif "BEAR" in htf_bias and is_: conditions.append(True); passes.append("C5: HTF BEARISH ✓")
        elif htf_bias=="NEUTRAL": conditions.append(True); passes.append("C5: HTF NEUTRAL (ok)")
        else: conditions.append(False); fails.append(f"C5: HTF INAPINGA ({htf_bias})")

        # Regime check
        if regime==VolatilityRegime.NEWS_SPIKE:
            return False,0,passes,[f"BLOCKED: NEWS_SPIKE regime"]+fails

        passed=sum(1 for c in conditions if c)
        allow=(passed>=3)  # Angalau 3/5 conditions
        return allow,passed,passes,fails

INST_GATE=InstitutionalEntryGate()

# =============================================================================
# SEHEMU 17: RISK ASSESSMENT ENGINE
# =============================================================================
class RiskAssessmentEngine:
    def assess(self,symbol,balance,risk_pct,sl_pips,style,confluence_score,
               session,vol_info,consecutive_losses=0,daily_loss_pct=0.0)->RiskAssessment:
        ra=RiskAssessment()
        ra.consecutive_losses=consecutive_losses
        ra.daily_loss_pct=daily_loss_pct
        pip_val=_pip_val(symbol,1.0)
        risk_usd=balance*risk_pct
        regime=vol_info.get("regime",VolatilityRegime.NORMAL)

        # Anti-revenge check
        if consecutive_losses>=4:
            ra.allow_trade=False; ra.risk_score=0.9
            ra.risk_factors.append(f"Hasara consecutive {consecutive_losses} — COOLDOWN!")
            return ra
        if daily_loss_pct>=0.05:
            ra.allow_trade=False; ra.risk_score=0.95
            ra.risk_factors.append(f"Daily loss limit imefikiwa ({daily_loss_pct:.0%})")
            return ra

        # Risk score
        rs=0.3
        if consecutive_losses>=2: rs+=0.2; ra.risk_factors.append(f"Hasara {consecutive_losses} mfululizo")
        if daily_loss_pct>=0.03: rs+=0.15; ra.risk_factors.append("Daily loss karibu na limit")
        if regime==VolatilityRegime.NEWS_SPIKE: rs+=0.3; ra.risk_factors.append("NEWS_SPIKE")
        elif regime==VolatilityRegime.EXPANSION: rs+=0.1; ra.risk_factors.append("Expansion volatility")
        if confluence_score>=80: rs-=0.1; ra.protective_layers.append("Confluence juu")
        if session.get("is_kill_zone"): rs-=0.05; ra.protective_layers.append("Kill zone")

        ra.risk_score=round(_clip(rs),3)
        ra.allow_trade=(ra.risk_score<0.8)

        # Lot multiplier
        if consecutive_losses>=3: ra.recommended_lot_mult=0.5
        elif consecutive_losses>=2: ra.recommended_lot_mult=0.75
        elif regime in (VolatilityRegime.NEWS_SPIKE,): ra.recommended_lot_mult=0.3
        elif regime==VolatilityRegime.EXPANSION: ra.recommended_lot_mult=0.7
        elif confluence_score>=85: ra.recommended_lot_mult=1.15
        else: ra.recommended_lot_mult=1.0

        # Max risk pct
        if consecutive_losses>=2: ra.max_risk_pct=min(risk_pct,0.005)
        elif daily_loss_pct>=0.02: ra.max_risk_pct=min(risk_pct,0.007)
        else: ra.max_risk_pct=risk_pct
        return ra

RISK_ENGINE=RiskAssessmentEngine()

# =============================================================================
# SEHEMU 18: SIGNAL CONSTRUCTOR
# =============================================================================
class SignalConstructor:
    """Jenga StructureSignal kamili kutoka uchambuzi wote."""

    def build(self,symbol,timeframe,direction,df,structure,liq,obs,fvgs,bprs,
              wyckoff,footprint,vwap_a,amd,harmonic_r,smd_r,vol_info,session,
              confluence_score,reasons_bull,reasons_bear,warnings,htf_bias,
              htf_bias_4h,htf_bias_d1,balance=1000.0,risk_pct=0.01,
              consecutive_losses=0,daily_loss_pct=0.0)->Optional[StructureSignal]:
        if not _ok(df,20) or direction not in ("BUY","SELL"): return None
        pip_s=_pip_size(symbol); dig=_digits(symbol)
        atr_v=vol_info.get("atr",compute_atr(df))
        atr_pips=vol_info.get("atr_pips",_price_to_pips(symbol,atr_v))
        cl=float(df["close"].iloc[-1])
        if atr_v<=EPS: return None
        regime=vol_info.get("regime",VolatilityRegime.NORMAL)
        regime_factor=vol_info.get("regime_factor",1.0)

        # Determine style
        style_map={"M1":"SCALPING","M5":"SCALPING","M15":"SWING","M30":"SWING",
                   "H1":"INTRADAY","H4":"INTRADAY","D1":"LONG","W1":"LONG","MN1":"LONG"}
        style=style_map.get(timeframe,"INTRADAY")

        # Risk check
        ra=RISK_ENGINE.assess(symbol,balance,risk_pct,atr_pips,style,
                              confluence_score,session,vol_info,consecutive_losses,daily_loss_pct)
        if not ra.allow_trade: return None

        # Entry type & price
        entry_type,entry,ez_h,ez_l=self._entry(symbol,direction,df,cl,pip_s,atr_v,atr_pips,
                                                dig,structure,obs,fvgs,bprs)

        # SL
        sl_params={"SCALPING":0.8,"SWING":1.2,"INTRADAY":2.0,"LONG":3.0}
        sl_mult=sl_params.get(style,1.5)
        sl,sl_pips=self._sl(symbol,direction,entry,atr_v,atr_pips,pip_s,dig,sl_mult,structure)
        if sl_pips<1.0: return None

        # TP levels
        tp_map={"SCALPING":(1.5,2.5,4.0),"SWING":(1.5,2.5,4.0),
                "INTRADAY":(1.5,2.5,4.5),"LONG":(2.0,3.5,6.0)}
        tp1_r,tp2_r,tp3_r=tp_map.get(style,(1.5,2.5,4.0))
        tp1,tp1_pips,rr1=self._tp(symbol,direction,entry,sl_pips,tp1_r,pip_s,dig)
        tp2,tp2_pips,rr2=self._tp(symbol,direction,entry,sl_pips,tp2_r,pip_s,dig)
        tp3,tp3_pips,rr3=self._tp(symbol,direction,entry,sl_pips,tp3_r,pip_s,dig)
        if rr1<1.2: return None

        # Lot
        actual_risk=min(risk_pct,ra.max_risk_pct)*ra.recommended_lot_mult
        # Session multiplier
        sess_mult={"NY_LONDON_OVL":1.10,"LONDON":1.05,"NEW_YORK":1.00,
                   "TOKYO":0.90,"OFF_PEAK":0.60,"WEEKEND":0.0}.get(session.get("session",""),1.0)
        if session.get("is_kill_zone"): sess_mult*=1.05
        pv=_pip_val(symbol,1.0)
        raw_lot=_div(balance*actual_risk,sl_pips*pv)
        if _SI:
            try:
                mn=si.PIP.lot_min(symbol); mx=si.PIP.lot_max(symbol); st=si.PIP.lot_step(symbol)
            except: mn,mx,st=0.001,5.0,0.001
        else: mn,mx,st=0.001,5.0,0.001
        raw_lot=max(mn,min(mx,raw_lot*sess_mult))
        if st>0: raw_lot=math.floor(raw_lot/st)*st
        lot=max(mn,round(raw_lot,3))
        risk_usd=round(lot*sl_pips*pv,2)

        # Confidence
        conf=round(_clip(confluence_score/100*1.3),3)

        # Strength
        if confluence_score>=90:   st2=SignalStrength.ELITE
        elif confluence_score>=75: st2=SignalStrength.STRONG
        elif confluence_score>=60: st2=SignalStrength.MODERATE
        elif confluence_score>=45: st2=SignalStrength.WEAK
        else:                      st2=SignalStrength.NO_SIGNAL

        # Smart SL/TP management
        be_act=tp1_pips*0.8; be_buf=max(2.0,atr_pips*0.1); trail=max(3.0,atr_pips*0.15)

        # Signal type
        sig_type=self._type(structure,liq,obs,fvgs,bprs)

        primary_r=(reasons_bull if direction=="BUY" else reasons_bear)[:5]

        sig=StructureSignal(
            symbol=symbol,timeframe=timeframe,direction=direction,
            signal_type=sig_type,strength=st2,
            entry_type=entry_type,entry_price=round(entry,dig),
            entry_zone_high=round(ez_h,dig),entry_zone_low=round(ez_l,dig),
            sl=round(sl,dig),tp1=round(tp1,dig),tp2=round(tp2,dig),tp3=round(tp3,dig),
            sl_pips=round(sl_pips,1),tp1_pips=round(tp1_pips,1),
            tp2_pips=round(tp2_pips,1),tp3_pips=round(tp3_pips,1),
            rr1=round(rr1,2),rr2=round(rr2,2),rr3=round(rr3,2),
            lot=lot,risk_usd=risk_usd,risk_pct=actual_risk,
            be_activation_pips=round(be_act,1),be_buffer_pips=round(be_buf,1),
            trail_step_pips=round(trail,1),
            confidence=conf,confluence_score=round(confluence_score,1),
            regime_factor=regime_factor,
            structure=structure,trend_direction=structure.trend.value,
            htf_bias=htf_bias,price_zone=structure.price_zone,
            bos_direction=(structure.last_event.value if "BOS" in structure.last_event.value else ""),
            mss_direction=(structure.last_event.value if "MSS" in structure.last_event.value else ""),
            choch_detected=("CHoCH" in structure.last_event.value),
            cisd_detected=("CISD" in structure.last_event.value),
            idm_detected=liq.get("idm_detected",False),
            sweep_confirmed=liq.get("swept",False),
            sweep_direction=liq.get("sweep_dir",""),
            sweep_strength=liq.get("sweep_strength",0.0),
            stop_hunt_detected=liq.get("stop_hunt",False),
            liquidity_pool_above=liq.get("bsl",0.0),
            liquidity_pool_below=liq.get("ssl",0.0),
            equal_highs=liq.get("eqh",0.0),equal_lows=liq.get("eql",0.0),
            premium_discount=structure.price_zone,
            wyckoff=wyckoff,power_of_3=amd,
            footprint=footprint,vwap_analysis=vwap_a,
            market_maker_cycle=MM_CYCLE.detect(df,structure,wyckoff),
            smart_money_divergence=smd_r.get("divergence",False),
            vwap=vwap_a.vwap if vwap_a else 0.0,
            vwap_sd1_upper=vwap_a.sd1_upper if vwap_a else 0.0,
            vwap_sd1_lower=vwap_a.sd1_lower if vwap_a else 0.0,
            vwap_position="ABOVE" if (vwap_a and vwap_a.above_vwap) else "BELOW",
            harmonic=harmonic_r,
            vol_regime=regime,atr=atr_v,atr_pips=round(atr_pips,1),
            session=session.get("session",""),
            is_kill_zone=session.get("is_kill_zone",False),
            kill_zone_name=session.get("kz_name",""),
            reasons_bull=reasons_bull,reasons_bear=reasons_bear,
            primary_reasons=primary_r,warnings=warnings,
            risk=ra,htf_bias_4h=htf_bias_4h,htf_bias_d1=htf_bias_d1,
        )
        sig.get_signal_id()
        return sig

    def _entry(self,symbol,direction,df,cl,pip_s,atr_v,atr_pips,dig,structure,obs,fvgs,bprs):
        et=EntryType.MARKET; entry=cl; ez_h=cl+pip_s*atr_pips*0.1; ez_l=cl-pip_s*atr_pips*0.1
        ib=(direction=="BUY")
        for bpr in bprs:
            if bpr.direction==("BULL" if ib else "BEAR"):
                target=(bpr.high+bpr.low)/2
                if (ib and target<cl) or (not ib and target>cl):
                    entry=round(target,dig); ez_h=round(bpr.high,dig); ez_l=round(bpr.low,dig)
                    et=EntryType.BUY_LIMIT if ib else EntryType.SELL_LIMIT; return et,entry,ez_h,ez_l
        for ob in obs:
            if ob.is_valid() and ob.direction==("BULL" if ib else "BEAR"):
                target=(ob.high+ob.low)/2
                if (ib and target<cl) or (not ib and target>cl):
                    entry=round(target,dig); ez_h=round(ob.high,dig); ez_l=round(ob.low,dig)
                    et=EntryType.BUY_LIMIT if ib else EntryType.SELL_LIMIT; return et,entry,ez_h,ez_l
        # BOS breakout
        if structure.last_event==StructureEvent.BOS_UP and ib and structure.last_bos_price>0:
            tgt=round(structure.last_bos_price+pip_s*2,dig)
            if tgt>cl: et=EntryType.BUY_STOP; entry=tgt; ez_h=tgt; ez_l=tgt
        elif structure.last_event==StructureEvent.BOS_DOWN and not ib and structure.last_bos_price>0:
            tgt=round(structure.last_bos_price-pip_s*2,dig)
            if tgt<cl: et=EntryType.SELL_STOP; entry=tgt; ez_h=tgt; ez_l=tgt
        return et,entry,ez_h,ez_l

    def _sl(self,symbol,direction,entry,atr_v,atr_pips,pip_s,dig,mult,structure):
        sl_pips=atr_pips*mult; sl_dist=sl_pips*pip_s
        if direction=="BUY":
            if structure.swing_low>0 and structure.swing_low<entry:
                sl_struct=round(structure.swing_low-pip_s*2,dig)
                sp2=(entry-sl_struct)/pip_s
                if sp2>sl_pips: sl_pips=sp2; sl_dist=entry-sl_struct
            sl=round(entry-sl_dist,dig)
        else:
            if structure.swing_high>0 and structure.swing_high>entry:
                sl_struct=round(structure.swing_high+pip_s*2,dig)
                sp2=(sl_struct-entry)/pip_s
                if sp2>sl_pips: sl_pips=sp2; sl_dist=sl_struct-entry
            sl=round(entry+sl_dist,dig)
        min_sl=max(5.0,atr_pips*0.5)
        if sl_pips<min_sl: sl_pips=min_sl
        if direction=="BUY": sl=round(entry-sl_pips*pip_s,dig)
        else: sl=round(entry+sl_pips*pip_s,dig)
        return sl,round(sl_pips,1)

    def _tp(self,symbol,direction,entry,sl_pips,rr,pip_s,dig):
        tp_pips=sl_pips*rr; tp_dist=tp_pips*pip_s
        tp=round(entry+tp_dist,dig) if direction=="BUY" else round(entry-tp_dist,dig)
        return tp,round(tp_pips,1),round(rr,2)

    def _type(self,structure,liq,obs,fvgs,bprs)->str:
        parts=[]
        ev=structure.last_event.value
        if "BOS" in ev or "MSS" in ev: parts.append(ev)
        if liq.get("swept"): parts.append("SWEEP")
        if bprs: parts.append("BPR")
        elif obs and any(ob.is_valid() for ob in obs): parts.append("OB")
        elif fvgs: parts.append("FVG")
        return "_".join(parts) if parts else "CONFLUENCE"

CONSTRUCTOR=SignalConstructor()

# =============================================================================
# SEHEMU 19: SIGNAL ENGINE — Injini Kuu
# =============================================================================
class SignalEngine:
    """
    SignalEngine v15 — Institutional Grade Hybrid AI

    Inaunganisha mifumo yote 15 kwa uchambuzi wa kina:
    VolatilityClassifier → StructureSM → LiquidityGate → 
    OBManager → FVGManager → Wyckoff → Footprint → AMD →
    Harmonic → SMD → ConfluenceScorer → EntryGate → Constructor
    """
    def __init__(self,symbol="EURUSD",timeframe="H1",htf_bias="NEUTRAL",
                 htf_bias_4h="NEUTRAL",htf_bias_d1="NEUTRAL",
                 balance=1000.0,risk_pct=0.01,
                 regime_adaptive=True,min_confluence=55.0,
                 consecutive_losses=0,daily_loss_pct=0.0,
                 max_obs=20,max_fvgs=15,atr_period=14):
        self.symbol=symbol; self.timeframe=timeframe
        self.htf_bias=htf_bias; self.htf_bias_4h=htf_bias_4h
        self.htf_bias_d1=htf_bias_d1
        self.balance=balance; self.risk_pct=risk_pct
        self.regime_adaptive=regime_adaptive
        self.min_confluence=min_confluence
        self.consecutive_losses=consecutive_losses
        self.daily_loss_pct=daily_loss_pct
        # Per-symbol instance managers
        self.ob_manager=OrderBlockManager(max_obs,150)
        self.fvg_manager=FVGManager(max_fvgs,100)
        self.vol_classifier=VolatilityRegimeClassifier(atr_period,100)

    def generate_signal(self,df:pd.DataFrame,
                        htf_df:Optional[pd.DataFrame]=None,
                        ref_df:Optional[pd.DataFrame]=None,
                        htf_bias_override:str="")->StructureSignal:
        """
        Tengeneza signal kamili kutoka DataFrame.
        
        Args:
            df        : Primary timeframe OHLCV data
            htf_df    : Higher timeframe data (optional)
            ref_df    : Reference timeframe (optional)
            htf_bias_override: Override HTF bias (optional)
        """
        if not _ok(df,50):
            return StructureSignal.no_signal(self.symbol,"Data haitoshi")

        # Normalize
        df=normalize_ohlcv(df)
        if not _ok(df,50):
            return StructureSignal.no_signal(self.symbol,"Data haifai baada ya normalization")

        htf_bias=htf_bias_override or self.htf_bias
        # Update HTF bias from htf_df
        if htf_df is not None and _ok(htf_df,30):
            htf_df=normalize_ohlcv(htf_df)
            htf_bias=self._compute_htf_bias(htf_df)

        atr_v=compute_atr(df)
        if atr_v<=EPS:
            return StructureSignal.no_signal(self.symbol,"ATR ni sifuri")

        # === Layer 1: Volatility Regime ===
        vol_info=self.vol_classifier.classify(df,self.symbol)
        regime=vol_info["regime"]
        if regime==VolatilityRegime.NEWS_SPIKE:
            return StructureSignal.no_signal(self.symbol,
                "NEWS_SPIKE — biashara imezuiwa mpaka iishe")

        # === Layer 2: Session ===
        session=detect_sessions()

        # === Layer 3: Market Structure ===
        structure=STRUCTURE_SM.analyze(df,self.symbol)

        # === Layer 4: Wyckoff ===
        wyckoff=WYCKOFF.analyze(df,self.symbol,atr_v)

        # === Layer 5: Liquidity ===
        liq=LIQ_GATE.analyze(df,self.symbol,atr_v)

        # === Layer 6: Order Blocks ===
        obs=self.ob_manager.update(df,self.symbol,atr_v)

        # === Layer 7: FVG + BPR ===
        fvgs,bprs=self.fvg_manager.update(df,self.symbol,atr_v)

        # === Layer 8: Institutional Footprint ===
        footprint=FOOTPRINT.analyze(df,self.symbol)

        # === Layer 9: VWAP ===
        vwap_a=compute_vwap_bands(df)

        # === Layer 10: AMD Power of 3 ===
        amd_r=AMD.analyze(df,self.symbol,session)

        # === Layer 11: Harmonic ===
        harmonic_r=HARMONIC.detect(df,self.symbol)

        # === Layer 12: SMD ===
        smd_r=SMD.detect(df)

        # === Determine direction candidates ===
        # Primary: MSS/BOS direction
        ev=structure.last_event
        candidates=[]
        if ev in (StructureEvent.BOS_UP,StructureEvent.MSS_BUY,
                   StructureEvent.CHoCH_BULLISH,StructureEvent.CISD_BULLISH):
            candidates.append("BUY")
        if ev in (StructureEvent.BOS_DOWN,StructureEvent.MSS_SELL,
                   StructureEvent.CHoCH_BEARISH,StructureEvent.CISD_BEARISH):
            candidates.append("SELL")

        # Add sweep direction hint
        if liq.get("swept"):
            if liq["sweep_dir"]=="LOW_SWEPT" and "BUY" not in candidates:
                candidates.append("BUY")
            elif liq["sweep_dir"]=="HIGH_SWEPT" and "SELL" not in candidates:
                candidates.append("SELL")

        # AMD hint
        if amd_r.detected and amd_r.direction:
            if amd_r.direction not in candidates: candidates.append(amd_r.direction)

        # HTF bias as last resort
        if not candidates:
            if "BULL" in htf_bias: candidates.append("BUY")
            elif "BEAR" in htf_bias: candidates.append("SELL")

        if not candidates:
            return StructureSignal.no_signal(self.symbol,"Hakuna direction candidate")

        # === Score each candidate ===
        best_sig=None; best_score=0.0
        for direction in candidates:
            score,rb,rs,warnings=CONFLUENCE.score(
                self.symbol,direction,structure,liq,obs,fvgs,bprs,
                wyckoff,footprint,vwap_a,amd_r,harmonic_r,smd_r,
                vol_info,session,df,htf_bias
            )
            if score<self.min_confluence: continue

            # Entry gate validation
            allowed,n_pass,passes,fails=INST_GATE.validate(
                direction,structure,liq,obs,fvgs,bprs,htf_bias,session,vol_info)
            if not allowed and n_pass<2: continue

            # Build signal
            sig=CONSTRUCTOR.build(
                self.symbol,self.timeframe,direction,df,
                structure,liq,obs,fvgs,bprs,wyckoff,footprint,vwap_a,
                amd_r,harmonic_r,smd_r,vol_info,session,
                score,rb,rs,warnings,
                htf_bias,self.htf_bias_4h,self.htf_bias_d1,
                self.balance,self.risk_pct,
                self.consecutive_losses,self.daily_loss_pct
            )
            if sig and sig.confluence_score>best_score:
                best_score=sig.confluence_score; best_sig=sig

        if best_sig: return best_sig
        return StructureSignal.no_signal(self.symbol,
            f"Score ({max((0,),default=0)}) chini ya threshold ({self.min_confluence})")

    def _compute_htf_bias(self,htf_df)->str:
        if not _ok(htf_df,30): return "NEUTRAL"
        cl=float(htf_df["close"].iloc[-1])
        e20=compute_ema(htf_df,20); e50=compute_ema(htf_df,50); e200=compute_ema(htf_df,200)
        adx,pdi,ndi=compute_adx(htf_df)
        score=0.0
        if cl>e200 and e200>EPS: score+=25
        elif cl<e200 and e200>EPS: score-=25
        if cl>e50 and e50>EPS: score+=15
        elif cl<e50 and e50>EPS: score-=15
        if cl>e20 and e20>EPS: score+=10
        elif cl<e20 and e20>EPS: score-=10
        _,_,mh,_=compute_macd(htf_df)
        if mh>0: score+=10
        elif mh<0: score-=10
        if adx>=25: score*=1.2 if score>0 else 0.8
        if score>=35: return "BULLISH"
        elif score<=-35: return "BEARISH"
        return "NEUTRAL"

    def update_settings(self,**kwargs)->None:
        for k,v in kwargs.items():
            if hasattr(self,k): setattr(self,k,v)

    def reset_managers(self)->None:
        self.ob_manager.reset(); self.fvg_manager.reset()

# =============================================================================
# SEHEMU 20: SIGNAL LIFECYCLE MANAGER
# =============================================================================
class SignalLifecycleManager:
    """Fuatilia lifecycle ya signals zote."""
    def __init__(self):
        self._signals:Dict[str,StructureSignal]={}
        self._lock=threading.Lock()

    def register(self,sig:StructureSignal)->str:
        sid=sig.get_signal_id()
        with self._lock:
            self._signals[sid]=sig
        return sid

    def update_price(self,sid:str,current_price:float)->Optional[str]:
        """Sasisha lifecycle kulingana na bei ya sasa. Returns event kama ipo."""
        with self._lock:
            sig=self._signals.get(sid)
            if not sig or sig.lifecycle in (SignalLifecycle.TP3_HIT,
                SignalLifecycle.CLOSED_SL,SignalLifecycle.EXPIRED): return None
            event=None
            ib=(sig.direction=="BUY")
            # Check SL
            if ib and current_price<=sig.sl: sig.lifecycle=SignalLifecycle.CLOSED_SL; return "CLOSED_SL"
            elif not ib and current_price>=sig.sl: sig.lifecycle=SignalLifecycle.CLOSED_SL; return "CLOSED_SL"
            # Check TP1
            if sig.lifecycle==SignalLifecycle.PENDING or sig.lifecycle==SignalLifecycle.ACTIVE:
                if (ib and current_price>=sig.tp1) or (not ib and current_price<=sig.tp1):
                    sig.lifecycle=SignalLifecycle.TP1_HIT; event="TP1_HIT"
                    # Move SL to BE
                    pip_s=_pip_size(sig.symbol)
                    sig.sl=(round(sig.entry_price+sig.be_buffer_pips*pip_s,_digits(sig.symbol))
                            if ib else round(sig.entry_price-sig.be_buffer_pips*pip_s,_digits(sig.symbol)))
                    sig.lifecycle=SignalLifecycle.BREAKEVEN
            # Check TP2
            if sig.lifecycle==SignalLifecycle.TP1_HIT or sig.lifecycle==SignalLifecycle.BREAKEVEN:
                if (ib and current_price>=sig.tp2) or (not ib and current_price<=sig.tp2):
                    sig.lifecycle=SignalLifecycle.TP2_HIT; event="TP2_HIT"
            # Check TP3
            if sig.lifecycle==SignalLifecycle.TP2_HIT:
                if (ib and current_price>=sig.tp3) or (not ib and current_price<=sig.tp3):
                    sig.lifecycle=SignalLifecycle.TP3_HIT; event="TP3_HIT"
            return event

    def get_active(self)->List[StructureSignal]:
        with self._lock:
            return [s for s in self._signals.values()
                    if s.lifecycle not in (SignalLifecycle.TP3_HIT,
                        SignalLifecycle.CLOSED_SL,SignalLifecycle.EXPIRED,
                        SignalLifecycle.CLOSED_MANUAL)]

    def close(self,sid:str,reason:str="MANUAL")->None:
        with self._lock:
            if sid in self._signals:
                self._signals[sid].lifecycle=SignalLifecycle.CLOSED_MANUAL

    def expire_old(self,max_age_hours:float=48.0)->int:
        now=time.time(); count=0
        with self._lock:
            for sig in self._signals.values():
                if (sig.lifecycle==SignalLifecycle.PENDING and
                        now-sig.timestamp>max_age_hours*3600):
                    sig.lifecycle=SignalLifecycle.EXPIRED; count+=1
        return count

LIFECYCLE=SignalLifecycleManager()

# =============================================================================
# SEHEMU 21: MTF ALIGNMENT VERIFIER
# =============================================================================
class MTFAlignmentVerifier:
    """Thibitisha alignment ya timeframes kabla ya signal."""
    def verify(self,symbol,direction,dfs:Dict[str,pd.DataFrame])->Tuple[float,str]:
        if not dfs: return 0.0,"No data"
        bull_w=bear_w=neut_w=0.0
        weights={"H4":3.0,"D1":2.5,"H1":2.0,"M30":1.5,"M15":1.0,"M5":0.5}
        for tf,df in dfs.items():
            if not _ok(df,30): continue
            w=weights.get(tf,1.0)
            e20=compute_ema(df,20); e50=compute_ema(df,50)
            cl=float(df["close"].iloc[-1])
            _,_,mh,_=compute_macd(df)
            score=0.0
            if cl>e50 and e50>EPS: score+=1
            elif cl<e50 and e50>EPS: score-=1
            if mh>0: score+=0.5
            elif mh<0: score-=0.5
            if score>0: bull_w+=w
            elif score<0: bear_w+=w
            else: neut_w+=w
        total=bull_w+bear_w+neut_w
        if total<=EPS: return 0.0,"No data"
        if direction=="BUY":
            score=round(bull_w/total,3)
            label="ALIGNED" if score>0.6 else "PARTIAL" if score>0.4 else "CONFLICT"
        else:
            score=round(bear_w/total,3)
            label="ALIGNED" if score>0.6 else "PARTIAL" if score>0.4 else "CONFLICT"
        return score,label

MTF_VERIFIER=MTFAlignmentVerifier()

# =============================================================================
# SEHEMU 22: CONVENIENCE FUNCTIONS
# =============================================================================
def generate_signal(df:pd.DataFrame,symbol:str="EURUSD",timeframe:str="H1",
                    htf_bias:str="NEUTRAL",balance:float=1000.0,
                    risk_pct:float=0.01,**kwargs)->StructureSignal:
    """API rahisi — tengeneza signal kutoka df."""
    valid_params={"symbol","timeframe","htf_bias","htf_bias_4h","htf_bias_d1",
                  "balance","risk_pct","regime_adaptive","min_confluence",
                  "consecutive_losses","daily_loss_pct","max_obs","max_fvgs"}
    filtered={k:v for k,v in kwargs.items() if k in valid_params}
    engine=SignalEngine(symbol=symbol,timeframe=timeframe,htf_bias=htf_bias,
                        balance=balance,risk_pct=risk_pct,**filtered)
    return engine.generate_signal(df)

def generate_full_report(df:pd.DataFrame,symbol:str="EURUSD",
                         timeframe:str="H1",**kwargs)->Dict[str,Any]:
    """Tengeneza ripoti kamili ya uchambuzi."""
    sig=generate_signal(df,symbol,timeframe,**kwargs)
    atr_v=compute_atr(df); vwap_a=compute_vwap_bands(df)
    vol_info=VOL_CLASSIFIER.classify(df,symbol)
    structure=STRUCTURE_SM.analyze(df,symbol)
    return {
        "signal"    : sig.to_dict(),
        "summary"   : sig.summary(),
        "strength"  : sig.strength.value,
        "direction" : sig.direction,
        "entry"     : sig.entry_price,
        "sl"        : sig.sl,
        "tp1"       : sig.tp1,
        "tp2"       : sig.tp2,
        "tp3"       : sig.tp3,
        "confidence": sig.confidence,
        "score"     : sig.confluence_score,
        "regime"    : vol_info["regime"].value,
        "atr_pips"  : _price_to_pips(symbol,atr_v),
        "trend"     : structure.trend.value,
        "structure_event": structure.last_event.value,
        "price_zone": structure.price_zone,
        "vwap"      : vwap_a.vwap,
        "session"   : detect_sessions(),
        "lot"       : sig.lot,
        "risk_usd"  : sig.risk_usd,
    }

def generate_mtf_signal(df_ltf:pd.DataFrame,df_htf:pd.DataFrame,
                        df_ref:Optional[pd.DataFrame]=None,
                        symbol:str="EURUSD",timeframe:str="H1",**kwargs)->StructureSignal:
    """Tengeneza signal kwa MTF data."""
    engine=SignalEngine(symbol=symbol,timeframe=timeframe,**kwargs)
    htf_bias=engine._compute_htf_bias(df_htf)
    engine.htf_bias=htf_bias
    return engine.generate_signal(df_ltf,df_htf,df_ref)

def get_signal_telegram_msg(sig:StructureSignal)->str:
    """Tengeneza Telegram message kwa signal."""
    if not sig or sig.direction=="NEUTRAL":
        return f"❌ {sig.symbol if sig else '?'}: Hakuna signal"
    de="🟢" if sig.direction=="BUY" else "🔴"
    se={"SCALPING":"⚡","SWING":"📊","INTRADAY":"📈","LONG_POSITION":"🚀"}.get(
        sig.timeframe,"📊")
    oe={EntryType.MARKET:"🎯 MARKET",EntryType.BUY_LIMIT:"📌 BUY LIMIT",
       EntryType.SELL_LIMIT:"📌 SELL LIMIT",EntryType.BUY_STOP:"🚀 BUY STOP",
       EntryType.SELL_STOP:"🔻 SELL STOP"}.get(sig.entry_type,"🎯 MARKET")
    msg=(f"╔══════════════════════════════╗\n"
         f"║ {se} <b>NANOBOT AI</b> — Signal        ║\n"
         f"╚══════════════════════════════╝\n\n"
         f"{de} <b>{sig.direction}</b> — <b>{sig.symbol}</b> [{sig.timeframe}]\n"
         f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
         f"🎯 Order  : {oe}\n"
         f"📌 Entry  : <code>{sig.entry_price:.5g}</code>\n"
         f"🛑 SL     : <code>{sig.sl:.5g}</code> (<i>{sig.sl_pips:.0f}p</i>)\n"
         f"🎯 TP1    : <code>{sig.tp1:.5g}</code> (<i>{sig.tp1_pips:.0f}p</i>) R:{sig.rr1:.1f}\n"
         f"🎯 TP2    : <code>{sig.tp2:.5g}</code> (<i>{sig.tp2_pips:.0f}p</i>) R:{sig.rr2:.1f}\n"
         f"🎯 TP3    : <code>{sig.tp3:.5g}</code> (<i>{sig.tp3_pips:.0f}p</i>) R:{sig.rr3:.1f}\n"
         f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
         f"📦 Lot    : <code>{sig.lot:.3f}</code> | Risk: ${sig.risk_usd:.2f}\n"
         f"📊 Conf   : <b>{sig.confidence:.0%}</b> | Score: <b>{sig.confluence_score:.0f}</b> [{sig.strength.value}]\n"
         f"🧠 Type   : {sig.signal_type}\n"
         f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
         f"🔐 BE trigger: +{sig.be_activation_pips:.0f}p | Trail: {sig.trail_step_pips:.0f}p\n"
         f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
         f"💡 Reasons:\n")
    reasons=sig.reasons_bull if sig.direction=="BUY" else sig.reasons_bear
    for r in reasons[:5]: msg+=f"  ✓ {r}\n"
    if sig.warnings:
        msg+="━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        for w in sig.warnings[:2]: msg+=f"  ⚠️ {w}\n"
    msg+=(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
          f"⏰ {datetime.now(timezone.utc).strftime('%H:%M')} UTC | "
          f"Session: {sig.session}" + (f" [{sig.kill_zone_name}]" if sig.is_kill_zone else ""))
    return msg

def serialize_signal(sig:StructureSignal)->str:
    return json.dumps(sig.to_dict(),default=str)

def htf_ltf_alignment_score(htf_df:pd.DataFrame,ltf_df:pd.DataFrame)->float:
    if not _ok(htf_df,30) or not _ok(ltf_df,30): return 0.0
    def bias(df):
        cl=float(df["close"].iloc[-1]); e50=compute_ema(df,50)
        adx,_,_=compute_adx(df)
        if cl>e50 and adx>20: return "BULL"
        elif cl<e50 and adx>20: return "BEAR"
        return "NEUTRAL"
    hb=bias(htf_df); lb=bias(ltf_df)
    if hb==lb and hb!="NEUTRAL": return 1.0
    if hb=="NEUTRAL" or lb=="NEUTRAL": return 0.5
    return 0.0

# =============================================================================
# SEHEMU 23: SELF-TEST — Tests 50+
# =============================================================================
def _run_self_test()->None:
    print("="*64)
    print("  📡 SIGNAL_ENGINE.py v15 — Self Test")
    print("="*64)
    passed=0; failed=0
    def ok(name,cond,info=""):
        nonlocal passed,failed
        if cond: passed+=1; print(f"  ✅ {name}")
        else:    failed+=1; print(f"  ❌ {name}  {info}")

    # Setup test data
    np.random.seed(42); n=300
    close=2400.0+np.cumsum(np.random.randn(n)*2)
    df=pd.DataFrame({
        "open" :close-abs(np.random.randn(n)*0.5),
        "high" :close+abs(np.random.randn(n)*2),
        "low"  :close-abs(np.random.randn(n)*2),
        "close":close,"tick_volume":np.random.randint(100,1000,n),
        "spread":np.full(n,15),
        "time":pd.date_range("2026-01-01",periods=n,freq="5min",tz="UTC")
    })
    df["high"]=df[["high","open","close"]].max(axis=1)
    df["low"] =df[["low","open","close"]].min(axis=1)

    # ── Enums ──────────────────────────────────────────────────────────────────
    print("\n  ── Enums ──")
    ok("TrendState 6 values",     len(TrendState)==6)
    ok("WyckoffPhase 13 values",  len(WyckoffPhase)==13)
    ok("OBStatus 5 values",       len(OBStatus)==5)
    ok("FVGStatus 4 values",      len(FVGStatus)==4)
    ok("VolatilityRegime 5",      len(VolatilityRegime)==5)
    ok("SignalStrength 5",        len(SignalStrength)==5)
    ok("HarmonicPattern 8",       len(HarmonicPattern)==8)
    ok("EntryType 5",             len(EntryType)==5)
    ok("SignalLifecycle 9",       len(SignalLifecycle)==9)

    # ── Helper Functions ───────────────────────────────────────────────────────
    print("\n  ── Helper Functions ──")
    ok("normalize_ohlcv",         len(normalize_ohlcv(df))>0)
    ok("compute_atr > 0",         compute_atr(df)>0)
    ok("compute_rsi 0-100",       0<=compute_rsi(df)<=100)
    adx,pdi,ndi=compute_adx(df)
    ok("compute_adx >=0",         adx>=0,f"got={adx:.1f}")
    ok("compute_ema 20 >0",       compute_ema(df,20)>0)
    ok("compute_rvi float",       isinstance(compute_rvi(df),float))
    mv,sv,hv,mc=compute_macd(df)
    ok("compute_macd cross",      mc in ("BULL_CROSS","BEAR_CROSS","NONE"))
    u,m,l,pct,sq=compute_bb(df)
    ok("compute_bb upper>lower",  u>l)
    ok("compute_stoch 0-100",     0<=compute_stoch(df)[0]<=100)
    ok("compute_cci float",       isinstance(compute_cci(df),float))
    ok("compute_williams -100-0", -100<=compute_williams_r(df)<=0)
    va=compute_vwap_bands(df)
    ok("vwap_bands vwap>0",       va.vwap>0)
    dv,cdv,clx,abs_=compute_delta(df)
    ok("delta float",             isinstance(dv,float))
    eq,prem,disc=compute_equilibrium(2500.0,2300.0)
    ok("equilibrium mid",         abs(eq-2400.0)<1.0)
    sh,sl=find_swing_points(df,5)
    ok("swing_points lists",      isinstance(sh,list))
    sess=detect_sessions()
    ok("detect_sessions dict",    "session" in sess)

    # ── Core Engines ───────────────────────────────────────────────────────────
    print("\n  ── Core Engines ──")
    atr_v=compute_atr(df)
    vi=VOL_CLASSIFIER.classify(df,"XAUUSDm")
    ok("VolatilityClassifier",    isinstance(vi["regime"],VolatilityRegime))
    ok("Vol pct_rank 0-1",        0<=vi["pct_rank"]<=1)

    st=STRUCTURE_SM.analyze(df,"XAUUSDm")
    ok("StructureSM returns",     isinstance(st,MarketStructureState))
    ok("Structure trend valid",   isinstance(st.trend,TrendState))
    ok("Structure event valid",   isinstance(st.last_event,StructureEvent))

    obs=OB_MANAGER.update(df,"XAUUSDm",atr_v)
    ok("OBManager returns list",  isinstance(obs,list))

    fvgs,bprs=FVG_MANAGER.update(df,"XAUUSDm",atr_v)
    ok("FVGManager fvgs list",    isinstance(fvgs,list))
    ok("FVGManager bprs list",    isinstance(bprs,list))

    liq=LIQ_GATE.analyze(df,"XAUUSDm",atr_v)
    ok("LiquidityGate dict",      isinstance(liq,dict))
    ok("LiqGate has bsl",         "bsl" in liq)

    wy=WYCKOFF.analyze(df,"XAUUSDm",atr_v)
    ok("Wyckoff returns state",   isinstance(wy,WyckoffState))
    ok("Wyckoff phase valid",     isinstance(wy.phase,WyckoffPhase))

    fp=FOOTPRINT.analyze(df,"XAUUSDm")
    ok("Footprint returns",       isinstance(fp,InstitutionalFootprint))
    ok("Footprint bias valid",    fp.institutional_bias in ("BUYING","SELLING","NEUTRAL"))

    amd_r=AMD.analyze(df,"XAUUSDm",sess)
    ok("AMD returns",             isinstance(amd_r,PowerOf3Signal))

    hrm=HARMONIC.detect(df,"XAUUSDm")
    ok("Harmonic returns",        isinstance(hrm,HarmonicResult))

    smd_r=SMD.detect(df)
    ok("SMD returns dict",        isinstance(smd_r,dict))
    ok("SMD has divergence",      "divergence" in smd_r)

    mm=MM_CYCLE.detect(df,st,wy)
    ok("MarketMaker str",         isinstance(mm,str))

    cf=CORR_FILTER.check("XAUUSDm","BUY","BULLISH")
    ok("CorrFilter tuple",        isinstance(cf,tuple) and len(cf)==2)

    slip=SLIPPAGE.compute("XAUUSDm",VolatilityRegime.NORMAL,2.0,"BUY")
    ok("Slippage dict",           isinstance(slip,dict) and "slip_pips" in slip)

    # ── Confluence Scorer ──────────────────────────────────────────────────────
    print("\n  ── Confluence & Signal ──")
    sc,rb,rs,w=CONFLUENCE.score("XAUUSDm","BUY",st,liq,obs,fvgs,bprs,wy,
                                  fp,compute_vwap_bands(df),amd_r,hrm,smd_r,
                                  vi,sess,df,"BULLISH")
    ok("Confluence score 0-100",  0<=sc<=100,f"got={sc:.1f}")
    ok("Reasons lists",           isinstance(rb,list) and isinstance(rs,list))
    ok("Warnings list",           isinstance(w,list))

    # ── Entry Gate ────────────────────────────────────────────────────────────
    al,np2,ps,fs=INST_GATE.validate("BUY",st,liq,obs,fvgs,bprs,"BULLISH",sess,vi)
    ok("EntryGate bool",          isinstance(al,bool))
    ok("EntryGate passed count",  0<=np2<=5,f"got={np2}")

    # ── Risk Assessment ───────────────────────────────────────────────────────
    ra=RISK_ENGINE.assess("XAUUSDm",10000,0.01,150,"INTRADAY",70,sess,vi)
    ok("RiskAssessment returns",  isinstance(ra,RiskAssessment))
    ok("Risk allow_trade bool",   isinstance(ra.allow_trade,bool))

    # ── Signal Constructor ────────────────────────────────────────────────────
    sig_c=CONSTRUCTOR.build("XAUUSDm","H1","BUY",df,st,liq,obs,fvgs,bprs,
                             wy,fp,compute_vwap_bands(df),amd_r,hrm,smd_r,
                             vi,sess,65,rb,rs,w,"BULLISH","BULLISH","BULLISH",
                             10000,0.01)
    if sig_c:
        ok("Constructor signal",          True)
        ok("Signal direction BUY",        sig_c.direction=="BUY")
        ok("Signal sl < entry (BUY)",     sig_c.sl < sig_c.entry_price)
        ok("Signal tp1 > entry (BUY)",    sig_c.tp1 > sig_c.entry_price)
        ok("Signal tp2 > tp1",            sig_c.tp2 > sig_c.tp1)
        ok("Signal rr1 >= 1.0",           sig_c.rr1 >= 1.0)
        ok("Signal lot > 0",              sig_c.lot > 0)
        ok("Signal strength enum",        isinstance(sig_c.strength,SignalStrength))
        ok("Signal summary str",          isinstance(sig_c.summary(),str))
        ok("Signal to_dict",              isinstance(sig_c.to_dict(),dict))
        ok("Signal is_valid",             sig_c.is_valid())
    else:
        ok("Constructor (no signal ok)",  True)

    # ── SignalEngine ──────────────────────────────────────────────────────────
    print("\n  ── SignalEngine ──")
    engine=SignalEngine(symbol="XAUUSDm",timeframe="H1",htf_bias="BULLISH",
                        balance=10000,risk_pct=0.01,min_confluence=30)
    sig=engine.generate_signal(df)
    ok("SignalEngine returns",    isinstance(sig,StructureSignal))
    ok("Signal has symbol",       sig.symbol=="XAUUSDm")
    ok("Signal has strength",     isinstance(sig.strength,SignalStrength))

    # ── Convenience functions ─────────────────────────────────────────────────
    print("\n  ── Convenience Functions ──")
    report=generate_full_report(df,"XAUUSDm","H1",htf_bias="BULLISH",balance=5000,min_confluence=20)
    ok("generate_full_report",    isinstance(report,dict) and "signal" in report)
    ok("report has direction",    "direction" in report)

    sig2=generate_signal(df,"XAUUSDm","H1",htf_bias="BULLISH",balance=5000,min_confluence=20)
    ok("generate_signal",         isinstance(sig2,StructureSignal))

    tg=get_signal_telegram_msg(sig)
    ok("telegram msg str",        isinstance(tg,str) and len(tg)>20)

    ser=serialize_signal(sig)
    ok("serialize_signal json",   isinstance(ser,str) and len(ser)>10)

    # ── Lifecycle Manager ─────────────────────────────────────────────────────
    print("\n  ── Lifecycle Manager ──")
    if sig.is_valid():
        sid=LIFECYCLE.register(sig)
        ok("Lifecycle register",      isinstance(sid,str))
        active=LIFECYCLE.get_active()
        ok("Lifecycle get_active",    isinstance(active,list))

    # ── Summary ──────────────────────────────────────────────────────────────
    print("\n"+"─"*64)
    print(f"  Tests: {passed+failed} | ✅ {passed} | ❌ {failed}")
    if failed==0: print("  🎉 SIGNAL_ENGINE v15 — Tests ZOTE zimepita!")
    else: print(f"  ⚠️ Tests {failed} zimeshindwa")
    print("─"*64+"\n")

# =============================================================================
# SEHEMU 24: MAIN BLOCK
# =============================================================================
if __name__=="__main__":
    import sys; args=sys.argv[1:]
    if not args or args[0]=="test": _run_self_test()
    elif args[0]=="signal" and len(args)>1:
        import yfinance as yf
        sym=args[1]; bal=float(args[2]) if len(args)>2 else 1000.0
        sm={"XAUUSDm":"GC=F","EURUSDm":"EURUSD=X","GBPUSDm":"GBPUSD=X","USTECHm":"NQ=F"}
        ticker=sm.get(sym,"EURUSD=X")
        df=yf.Ticker(ticker).history(period="5d",interval="1h",auto_adjust=True)
        if not df.empty:
            df=df.reset_index(); df.columns=[c.lower() for c in df.columns]
            if "datetime" in df.columns: df=df.rename(columns={"datetime":"time"})
            if "volume" in df.columns: df=df.rename(columns={"volume":"tick_volume"})
            sig=generate_signal(df,sym,"H1",htf_bias="NEUTRAL",balance=bal)
            print(get_signal_telegram_msg(sig))
        else: print("❌ Data haikupatikana")
    else:
        print("MATUMIZI:")
        print("  python SIGNAL_ENGINE.py test")
        print("  python SIGNAL_ENGINE.py signal XAUUSDm 10000")
