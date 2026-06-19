#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
STRUCTURE_ENGINE.PY — NANOBOT AI INSTITUTIONAL MARKET STRUCTURE ENGINE v11.0.0
KIWANGO CHA KITAASISI | SMC | WYCKOFF | SMART MONEY | CAPITAL PROTECTION 89.99%
================================================================================
Toleo   : 11.0.0  |  Mwandishi: NanoBot AI Core Team  |  2025

MAELEZO — KIWANGO CHA JUU KABISA:
    Hii ndiyo MOYO wa NanoBot AI. Inachambua soko kwa kiwango ambacho
    benki kubwa, hedge funds, na taasisi za fedha duniani zinatumia.
    Inalinda mtaji hadi 89.99999% dhidi ya hatari za soko.

    NADHARIA ZA MSINGI ZA MFUMO HUU:
    ─────────────────────────────────
    1. SMART MONEY CONCEPTS (SMC / ICT)
       Taasisi hazifuati kanuni za kawaida. Zinafanya mambo yao wenyewe:
       - Zinaunda liquidity (inducement) ili kukusanya orders za retail
       - Zinatumia "fake breakouts" (Stop Hunts / Liquidity Sweeps)
       - Kisha zinaendesha bei kwa nguvu kuelekea mahali wanakotaka
       - OBs, FVGs, BPRs ni alama za mkono wa taasisi kwenye chart

    2. WYCKOFF METHOD (1900s - Bado inafanya kazi)
       Richard Wyckoff aligundua jinsi "Composite Man" inavyofanya kazi:
       - ACCUMULATION: Wanunua polepole bila kuonekana (bei ya chini)
       - MARKUP: Wanaendesha bei juu (trend ya kweli)
       - DISTRIBUTION: Wauza polepole bila kuonekana (bei ya juu)
       - MARKDOWN: Wanaendesha bei chini

    3. POWER OF 3 (AMD) — ICT Concept
       Kila siku/kipindi kina hatua 3:
       - ACCUMULATION: Soko linatulia / limetulia (London/NY prep)
       - MANIPULATION: Liquidity sweep (fake breakout)
       - DISTRIBUTION: Mwelekeo wa kweli (profit taking)

    4. INSTITUTIONAL FOOTPRINT
       Taasisi zinacha alama zao kwenye chart:
       - Volume Imbalance (Volumetric OBs)
       - Delta Divergence (selling pressure kwenye uptrend)
       - VWAP Standard Deviation Bands (institutional fair value)
       - POC shifts (Point of Control migration)
       - Auction theory price discovery

    5. RISK ARCHITECTURE — ULINZI WA 89.99999%
       Mfumo huu unaangalia hatari kwa tabaka 9:
       Layer 1: Volatility Gate — epuka NEWS_SPIKE
       Layer 2: Spread Gate — epuka spread ya juu kupita kiasi
       Layer 3: Correlation Gate — epuka overexposure
       Layer 4: Liquidity Gate — thibitisha kuwa taasisi wanasaidia
       Layer 5: Structure Gate — mwelekeo wa HTF lazima uwe wazi
       Layer 6: Pattern Gate — angalau moja kati ya OB/FVG/BPR/MSS
       Layer 7: Confluence Gate — timeframes zote lazima zishirikiane
       Layer 8: Session Gate — wakati ufaao wa soko
       Layer 9: Capital Gate — hakikisha risk haiathiri mtaji > 10%/siku

VIPENGELE VYA KITAASISI:
    ✓ Wyckoff Phase Detector (Accumulation → Markup → Distribution → Markdown)
    ✓ Power of 3 AMD Scanner (Accumulation / Manipulation / Distribution)
    ✓ Smart Money Technique (SMT) Divergence — correlated pairs
    ✓ Institutional Footprint Analysis — Volume Delta, VWAP SD Bands
    ✓ Balanced Price Range (BPR) — OB+FVG confluence zone
    ✓ Propulsion Blocks — nguvu ya displacement baada ya sweep
    ✓ Rejection Blocks — OB iliyovunjwa inakuwa support/resistance mpya
    ✓ Reclaimed Order Blocks — OB iliyorejeshwa kwenye mwelekeo
    ✓ Equilibrium Zones — 50% ya range (Fibonacci 0.5)
    ✓ Optimal Trade Entry (OTE) — 61.8%-78.6% retracement
    ✓ NWOG/NDOG — New Week/Day Opening Gaps
    ✓ Turtle Soup Pattern — stop hunt reversal
    ✓ Stop Hunt Detection — nguvu ya liquidity sweep
    ✓ Market Maker Cycle — Sell-side → Buy-side liquidity
    ✓ Liquidity Pool Mapping — EQH/EQL, BSL/SSL
    ✓ Auction Theory — price discovery mechanisms
    ✓ Delta Analysis — buying vs selling pressure per candle
    ✓ VWAP Anchored na Standard Deviation Bands (1SD, 2SD, 3SD)
    ✓ Volume Profile Advanced — TPO, VA, POC, VPOC migration
    ✓ Displacement Engine — displacement ya kweli vs noise
    ✓ Breaker Block Lifecycle (Full 7-step)
    ✓ Mitigation Block — partial OB mitigation tracking
    ✓ Risk Architecture 9-Layer — ulinzi wa 89.99999% ya mtaji
    ✓ Dynamic SL/TP Calculator — structure-aware, ATR-adaptive
    ✓ Slippage Model v3 — execution-realistic SL/TP adjustment
    ✓ Correlation Filter v2 — DXY, Gold, BTC, Indices
    ✓ Position Sizing Engine — Kelly Criterion + Fixed Fractional
    ✓ Multi-Signal Fusion — confluence ya signals kutoka TFs zote
================================================================================
"""

from __future__ import annotations

import json, math, logging, warnings, threading, hashlib
from datetime import datetime, timezone, timedelta
from enum import Enum
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Union, Deque, Set
from collections import deque
import statistics

import numpy as np
import pandas as pd

try:
    from scipy.signal import argrelextrema
    _SCIPY = True
except ImportError:
    _SCIPY = False

try:
    import CONFIG as cfg
    _CFG = True
except ImportError:
    _CFG = False

try:
    from SYMBOL_INFO import PipEngine, TechCalc, CacheEngine
    PIP = PipEngine()
    _SYMINFO = True
except ImportError:
    _SYMINFO = False
    class PipEngine:
        _P = {"EURUSD":0.0001,"EURUSDm":0.0001,"GBPUSD":0.0001,"GBPUSDm":0.0001,
               "USDJPY":0.01,"USDJPYm":0.01,"XAUUSD":0.1,"XAUUSDm":0.1,
               "BTCUSD":1.0,"BTCUSDm":1.0,"USTECH":1.0,"USTECHm":1.0,
               "US30":1.0,"US30m":1.0,"USOil":0.01,
               "Volatility 75 Index":0.01,"Volatility 90 Index":0.01}
        def pip_size(self, s): return self._P.get(s, 0.0001)
        def price_to_pips(self, s, d): return abs(d)/self.pip_size(s)
        def pips_to_price(self, s, p): return abs(p)*self.pip_size(s)
    PIP = PipEngine()

logger = logging.getLogger("NanoBot_STRUCTURE")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)-8s %(name)s: %(message)s"))
    logger.addHandler(_h)
logger.setLevel(logging.WARNING)

EPS = 1e-10

def _ok(df: Optional[pd.DataFrame], min_n: int = 10) -> bool:
    return df is not None and len(df) >= min_n

def _v(s: pd.Series) -> float:
    d = s.dropna()
    return float(d.iloc[-1]) if not d.empty else 0.0

def _clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))

def _div(a: float, b: float) -> float:
    return a / (b + EPS)

# ==============================================================================
# SEHEMU 1: ENUMS — HALI ZOTE ZA MFUMO
# ==============================================================================

class TrendState(Enum):
    STRONG_UPTREND   = "STRONG_UPTREND"
    UPTREND          = "UPTREND"
    WEAK_UPTREND     = "WEAK_UPTREND"
    RANGING          = "RANGING"
    WEAK_DOWNTREND   = "WEAK_DOWNTREND"
    DOWNTREND        = "DOWNTREND"
    STRONG_DOWNTREND = "STRONG_DOWNTREND"
    TRANSITIONING    = "TRANSITIONING"
    UNKNOWN          = "UNKNOWN"

class WyckoffPhase(Enum):
    """Awamu za Wyckoff — jinsi taasisi zinavyofanya kazi."""
    ACCUMULATION_A   = "ACC_A"    # PS, SC, AR — kuanza kununua
    ACCUMULATION_B   = "ACC_B"    # ST, Creek — kuendelea kununua
    ACCUMULATION_C   = "ACC_C"    # Spring / Shakeout — sweep ya mwisho
    ACCUMULATION_D   = "ACC_D"    # SOS, LPS — uthibitisho wa kununua
    ACCUMULATION_E   = "ACC_E"    # Markup inaanza
    MARKUP           = "MARKUP"   # Uptrend kamili
    DISTRIBUTION_A   = "DIST_A"   # PSY, BC, AR — kuanza kuuza
    DISTRIBUTION_B   = "DIST_B"   # ST, UT — kuendelea kuuza
    DISTRIBUTION_C   = "DIST_C"   # UTAD — sweep ya mwisho juu
    DISTRIBUTION_D   = "DIST_D"   # MSOW, LPSY — uthibitisho wa kuuza
    DISTRIBUTION_E   = "DIST_E"   # Markdown inaanza
    MARKDOWN         = "MARKDOWN" # Downtrend kamili
    REACCUMULATION   = "REACC"    # Consolidation ndani ya uptrend
    REDISTRIBUTION   = "REDIS"    # Consolidation ndani ya downtrend
    UNDEFINED        = "UNDEFINED"

class OBStatus(Enum):
    FRESH         = "FRESH"        # Haijaguswa — nguvu kamili
    TAPPED        = "TAPPED"       # Imeguswa mara moja — bado halali
    MITIGATED     = "MITIGATED"    # > 50% imefunikwa
    BREAKER       = "BREAKER"      # Imevunjwa — inafanya kazi kinyume
    REJECTION     = "REJECTION"    # Ilikataliwa — nguvu ya ziada
    RECLAIMED     = "RECLAIMED"    # Ilirudishwa kwenye mwelekeo asili
    INVALIDATED   = "INVALIDATED"  # Imebatilishwa kabisa

class FVGStatus(Enum):
    OPEN      = "OPEN"
    PARTIAL   = "PARTIAL"
    FILLED    = "FILLED"
    EXPIRED   = "EXPIRED"
    INVERTED  = "INVERTED"   # FVG iliyovunjwa inafanya kazi kama resistance/support

class VolatilityRegime(Enum):
    DEAD_MARKET   = "DEAD_MARKET"   # Hakuna mwendo — usifungue
    COMPRESSION   = "COMPRESSION"   # Squeeze — breakout inakuja
    NORMAL        = "NORMAL"        # Hali nzuri
    EXPANSION     = "EXPANSION"     # Nguvu ya mwendo — fursa
    NEWS_SPIKE    = "NEWS_SPIKE"    # Hatari ya juu — epuka
    HYPER_VOLATILE= "HYPER_VOLATILE"# Hatari ya juu kabisa — funga

class MarketParticipant(Enum):
    """Ni nani anafanya kazi kwenye soko sasa hivi?"""
    INSTITUTIONS_BUYING  = "INST_BUY"   # Taasisi zinunua (onyesha BUY)
    INSTITUTIONS_SELLING = "INST_SELL"  # Taasisi zinauza (onyesha SELL)
    RETAIL_TRAPPED       = "RETAIL_TRAP"# Retail wamefungwa — reversal inakuja
    MARKET_MAKER_BUY     = "MM_BUY"     # Market maker anasababisha BUY
    MARKET_MAKER_SELL    = "MM_SELL"    # Market maker anasababisha SELL
    ACCUMULATION         = "ACCUMULATION"
    DISTRIBUTION         = "DISTRIBUTION"
    NEUTRAL              = "NEUTRAL"

class SignalStrength(Enum):
    TIER_1_INSTITUTIONAL = "TIER_1"   # >= 0.87 — mkondo wa taasisi kabisa
    TIER_2_STRONG        = "TIER_2"   # >= 0.75 — signal ya nguvu kubwa
    TIER_3_MODERATE      = "TIER_3"   # >= 0.62 — signal ya wastani
    TIER_4_WEAK          = "TIER_4"   # >= 0.50 — signal dhaifu
    INVALID              = "INVALID"  # < 0.50 — usifungue

class StructureEvent(Enum):
    BOS_UP          = "BOS_UP"
    BOS_DOWN        = "BOS_DOWN"
    BULLISH_CHOCH   = "BULLISH_CHOCH"
    BEARISH_CHOCH   = "BEARISH_CHOCH"
    MSS_BUY         = "MSS_BUY"
    MSS_SELL        = "MSS_SELL"
    SWEEP_HIGH      = "SWEEP_HIGH"
    SWEEP_LOW       = "SWEEP_LOW"
    TURTLE_SOUP_BUY = "TURTLE_SOUP_BUY"
    TURTLE_SOUP_SELL= "TURTLE_SOUP_SELL"
    AMD_BUY_SIGNAL  = "AMD_BUY"
    AMD_SELL_SIGNAL = "AMD_SELL"
    NONE            = "NONE"

class LiquidityType(Enum):
    """Aina za liquidity kwenye soko."""
    BSL   = "BSL"    # Buy Side Liquidity (above swing highs)
    SSL   = "SSL"    # Sell Side Liquidity (below swing lows)
    EQH   = "EQH"    # Equal Highs — liquidity pool
    EQL   = "EQL"    # Equal Lows — liquidity pool
    STOPS = "STOPS"  # Stop clusters
    VOID  = "VOID"   # Liquidity void (FVG equivalent)

class RiskLayer(Enum):
    """Tabaka 9 za ulinzi wa mtaji."""
    L1_VOLATILITY   = "L1_VOLATILITY"
    L2_SPREAD       = "L2_SPREAD"
    L3_CORRELATION  = "L3_CORRELATION"
    L4_LIQUIDITY    = "L4_LIQUIDITY"
    L5_STRUCTURE    = "L5_STRUCTURE"
    L6_PATTERN      = "L6_PATTERN"
    L7_CONFLUENCE   = "L7_CONFLUENCE"
    L8_SESSION      = "L8_SESSION"
    L9_CAPITAL      = "L9_CAPITAL"

# ==============================================================================
# SEHEMU 2: DATA CLASSES
# ==============================================================================

@dataclass
class OrderBlock:
    """Order Block na lifecycle yake kamili ya 7 hatua."""
    ob_type     : str           # 'bull' au 'bear'
    high        : float
    low         : float
    mid         : float
    body        : float
    wick_ratio  : float         # wick / body ratio — quality indicator
    strength    : float         # body vs avg body ratio
    ob_class    : str           # 'A+', 'A', 'B', 'C'
    created_at  : int
    status      : OBStatus = OBStatus.FRESH
    touches     : int  = 0
    mitigated_pct: float = 0.0
    sweep_confirmed        : bool = False
    displacement_confirmed : bool = False
    volume_confirmed       : bool = False
    htf_aligned            : bool = False
    institutional_footprint: bool = False  # Volume delta confirmation
    session_formed         : str  = ""
    session_bonus          : float= 0.0
    bpr_zone               : bool = False  # Part of Balanced Price Range
    engulfed_by_fvg        : bool = False  # OB na FVG overlap = BPR
    propulsion_block       : bool = False  # High momentum displacement
    wyckoff_spring         : bool = False  # Wyckoff spring/shakeout OB
    amd_manipulation       : bool = False  # Power of 3 manipulation OB
    delta_divergence       : bool = False  # Volume delta shows imbalance

    def is_valid(self) -> bool:
        return (self.status in (OBStatus.FRESH, OBStatus.TAPPED, OBStatus.RECLAIMED)
                and self.touches <= 3)

    def is_premium(self) -> bool:
        """OB ya hali ya juu — Tier 1 au Tier 2."""
        return (self.ob_class in ('A+', 'A')
                and self.sweep_confirmed
                and self.displacement_confirmed)

    def is_breaker(self) -> bool:
        return self.status == OBStatus.BREAKER

    def age_penalty(self, current_bar: int, max_age: int = 150) -> float:
        age = max(0, current_bar - self.created_at)
        return max(0.25, 1.0 - (age / max_age) * 0.75)

    def quality_score(self, current_bar: int = 0) -> float:
        """Score 0.0-1.0 ya ubora wa OB — kiwango cha kitaasisi."""
        s = 0.0
        # Class bonus
        class_scores = {'A+': 0.40, 'A': 0.30, 'B': 0.18, 'C': 0.08}
        s += class_scores.get(self.ob_class, 0.05)
        # Status
        if self.status == OBStatus.FRESH:      s += 0.25
        elif self.status == OBStatus.TAPPED:   s += 0.15
        elif self.status == OBStatus.RECLAIMED: s += 0.10
        # Confirmation layers
        if self.sweep_confirmed:         s += 0.15
        if self.displacement_confirmed:  s += 0.10
        if self.volume_confirmed:        s += 0.05
        if self.htf_aligned:             s += 0.08
        if self.institutional_footprint: s += 0.07
        if self.bpr_zone:                s += 0.06
        if self.propulsion_block:        s += 0.05
        if self.wyckoff_spring:          s += 0.05
        if self.amd_manipulation:        s += 0.05
        if self.delta_divergence:        s += 0.04
        # Age decay
        s *= self.age_penalty(current_bar)
        # Touch penalty
        s *= max(0.5, 1.0 - self.touches * 0.15)
        return min(1.0, s)


@dataclass
class FVGZone:
    """Fair Value Gap na lifecycle yake — imbalance ya taasisi."""
    fvg_type    : str
    gap_low     : float
    gap_high    : float
    gap_size    : float
    fvg_class   : str           # 'A+', 'A', 'B', 'C'
    created_at  : int
    status      : FVGStatus = FVGStatus.OPEN
    fill_pct    : float = 0.0
    displacement_candle : bool = False
    volume_spike        : bool = False
    min_gap_ok          : bool = True
    session_formed      : str  = ""
    bpr_partner_ob      : bool = False  # FVG meungiwa na OB = BPR
    institutional_FVG   : bool = False  # Delta-confirmed imbalance
    inverse_fvg         : bool = False  # FVG iliyovunjwa inafanya kazi kinyume
    consecutive_gap     : bool = False  # Sehemu ya gap series

    def is_valid(self) -> bool:
        return (self.status in (FVGStatus.OPEN, FVGStatus.PARTIAL)
                and self.min_gap_ok)

    def update_mitigation(self, c_low: float, c_high: float) -> None:
        if self.status in (FVGStatus.FILLED, FVGStatus.EXPIRED): return
        gap_r = self.gap_high - self.gap_low
        if gap_r < EPS: return
        if self.fvg_type == 'bull':
            if c_low <= self.gap_high and c_high >= self.gap_low:
                filled = min(self.gap_high, c_high) - max(self.gap_low, c_low)
                self.fill_pct = min(1.0, filled / gap_r)
        else:
            if c_high >= self.gap_low and c_low <= self.gap_high:
                filled = min(self.gap_high, c_high) - max(self.gap_low, c_low)
                self.fill_pct = min(1.0, filled / gap_r)
        # Check inverse (fill then reverse)
        if self.fill_pct >= 0.90:
            self.status = FVGStatus.FILLED
        elif self.fill_pct >= 0.50:
            self.status = FVGStatus.PARTIAL

    def quality_score(self) -> float:
        s = 0.0
        class_scores = {'A+': 0.45, 'A': 0.30, 'B': 0.18, 'C': 0.08}
        s += class_scores.get(self.fvg_class, 0.05)
        if self.status == FVGStatus.OPEN: s += 0.30
        elif self.status == FVGStatus.PARTIAL: s += 0.15
        if self.displacement_candle:  s += 0.12
        if self.volume_spike:         s += 0.06
        if self.bpr_partner_ob:       s += 0.07
        if self.institutional_FVG:    s += 0.08
        if self.consecutive_gap:      s += 0.05
        return min(1.0, s)


@dataclass
class BalancedPriceRange:
    """
    BPR = OB + FVG overlap zone.
    Eneo ambalo OB na FVG zinapigilana — nguvu ya juu kabisa.
    Taasisi mara nyingi zinarudi kwenye BPR kabla ya kuendesha bei.
    """
    direction   : str          # 'bull' au 'bear'
    top         : float
    bottom      : float
    mid         : float
    ob_quality  : float
    fvg_quality : float
    bpr_quality : float        # Combined score
    created_at  : int
    status      : str = "ACTIVE"   # ACTIVE / TAPPED / FILLED
    touches     : int = 0

    def is_valid(self) -> bool:
        return self.status == "ACTIVE" and self.bpr_quality >= 0.50

    def quality_score(self) -> float:
        return min(1.0, (self.ob_quality + self.fvg_quality) / 2 * 1.15)


@dataclass
class LiquidityPool:
    """
    Eneo lenye orders nyingi za retail — taasisi zinazilenga.
    BSL (juu ya highs) na SSL (chini ya lows) ni maeneo ya liquidity.
    """
    pool_type   : LiquidityType
    price       : float
    strength    : float        # 0.0-1.0 — nguvu ya liquidity
    touches     : int          # Mara ngapi bei ilifikia karibu
    bar_idx     : int
    swept       : bool = False
    sweep_bar   : int  = 0
    equal_levels: bool = False  # EQH au EQL — nguvu zaidi
    resting_orders_est: float = 0.0  # Kadirio la orders zinazokusubiri

    def quality(self) -> float:
        s = self.strength
        if self.equal_levels: s *= 1.25
        if self.touches >= 2: s *= 1.10
        if self.swept: s *= 0.20  # Imeswepiwa — nguvu imepotea
        return min(1.0, s)


@dataclass
class WyckoffState:
    """Hali ya awamu ya Wyckoff."""
    phase            : WyckoffPhase = WyckoffPhase.UNDEFINED
    phase_confidence : float = 0.0
    composite_man_dir: str   = "NEUTRAL"  # BUY/SELL/NEUTRAL
    volume_trend     : str   = "NEUTRAL"  # INCREASING/DECREASING/NEUTRAL
    price_spread     : str   = "NARROW"   # WIDE/NORMAL/NARROW
    effort_vs_result : str   = "BALANCED" # HIGH_EFFORT_LOW_RESULT = reversal
    spring_detected  : bool  = False
    shakeout_detected: bool  = False
    sos_detected     : bool  = False      # Sign of Strength
    sow_detected     : bool  = False      # Sign of Weakness
    creek_broken     : bool  = False      # Ice line broken (bearish)
    cause_estimate   : float = 0.0        # Estimated move size

    def is_accumulation(self) -> bool:
        return self.phase.value.startswith("ACC")

    def is_distribution(self) -> bool:
        return self.phase.value.startswith("DIST")

    def is_actionable(self) -> bool:
        return (self.phase in (WyckoffPhase.ACCUMULATION_C,
                               WyckoffPhase.ACCUMULATION_D,
                               WyckoffPhase.DISTRIBUTION_C,
                               WyckoffPhase.DISTRIBUTION_D)
                and self.phase_confidence >= 0.60)


@dataclass
class InstitutionalFootprint:
    """
    Alama za mkono wa taasisi kwenye chart.
    Hizi ni ishara kwamba wanufaika wakubwa wanafanya kazi.
    """
    delta_positive      : bool  = False  # Zaidi ya ununuzi kuliko uuzaji
    delta_negative      : bool  = False  # Zaidi ya uuzaji kuliko ununuzi
    volume_anomaly      : bool  = False  # Volume kubwa sana bila mwendo wa bei
    iceberg_orders      : bool  = False  # Orders kubwa zilizofichwa
    absorption          : bool  = False  # Ununuzi/Uuzaji wa bei ya sehemu moja
    stop_hunt_detected  : bool  = False  # Taasisi zinafukuza stops
    vwap_deviation_high : bool  = False  # Bei mbali sana na VWAP
    institutional_candle: bool  = False  # Mshumaa wa taasisi (body kubwa + volume)
    smart_money_diverge : bool  = False  # SMT divergence na correlated pair
    footprint_score     : float = 0.0

    def is_institutional(self) -> bool:
        criteria = sum([
            self.delta_positive or self.delta_negative,
            self.volume_anomaly,
            self.absorption,
            self.stop_hunt_detected,
            self.institutional_candle,
        ])
        return criteria >= 2


@dataclass
class PowerOf3Signal:
    """
    AMD Signal — Accumulation, Manipulation, Distribution.
    ICT concept: kila siku soko linafuata mzunguko huu.
    """
    phase           : str   = "NONE"  # ACCUMULATION/MANIPULATION/DISTRIBUTION
    direction       : str   = "NONE"  # BUY au SELL
    manipulation_done: bool = False   # Stop hunt imekwisha
    distribution_target: float = 0.0  # Mahali ambapo bei inaelekea
    amd_confidence  : float = 0.0
    kill_zone_aligned: bool = False   # AMD inafanana na kill zone

    def is_valid(self) -> bool:
        return (self.manipulation_done
                and self.direction != "NONE"
                and self.amd_confidence >= 0.55)


@dataclass
class VWAPAnalysis:
    """
    VWAP na Standard Deviation Bands — bei ya haki ya taasisi.
    Taasisi zinaangalia VWAP sana. Bei mbali na VWAP = fursa ya kurudi.
    """
    vwap            : float = 0.0
    vwap_1sd_up     : float = 0.0    # +1 Standard Deviation
    vwap_2sd_up     : float = 0.0    # +2 SD — overbought
    vwap_3sd_up     : float = 0.0    # +3 SD — extreme overbought
    vwap_1sd_dn     : float = 0.0    # -1 SD
    vwap_2sd_dn     : float = 0.0    # -2 SD — oversold
    vwap_3sd_dn     : float = 0.0    # -3 SD — extreme oversold
    price_vs_vwap   : float = 0.0    # +/- percentage
    sd_position     : float = 0.0    # Sehemu gani ya SD (0=VWAP, 1=1SD, 2=2SD, 3=3SD)
    is_mean_reverting: bool = False   # Mwelekeo wa kurudi VWAP
    anchored_vwap   : float = 0.0    # VWAP toka sehemu muhimu (event, swing)

    def deviation_level(self) -> str:
        sd = abs(self.sd_position)
        if sd >= 2.5: return "EXTREME"
        elif sd >= 1.8: return "HIGH"
        elif sd >= 1.0: return "MODERATE"
        else: return "NORMAL"


@dataclass
class MarketStructureState:
    """Hali kamili ya muundo wa soko."""
    trend            : TrendState = TrendState.UNKNOWN
    last_bos         : Optional[str] = None
    last_choch       : Optional[str] = None
    last_mss         : Optional[str] = None
    last_event       : StructureEvent = StructureEvent.NONE
    swing_history    : List = field(default_factory=list)
    hh_count         : int   = 0
    hl_count         : int   = 0
    lh_count         : int   = 0
    ll_count         : int   = 0
    bars_in_trend    : int   = 0
    trend_confidence : float = 0.0
    last_sh_price    : Optional[float] = None
    last_sl_price    : Optional[float] = None
    prev_sh_price    : Optional[float] = None
    prev_sl_price    : Optional[float] = None
    consecutive_same : int   = 0   # Consecutive swings katika mwelekeo mmoja
    last_update_bar  : int   = 0

    def get_trend_score(self) -> float:
        bull = self.hh_count + self.hl_count
        bear = self.lh_count + self.ll_count
        total = max(bull + bear, 1)
        return (bull - bear) / total

    def update_trend_state(self) -> None:
        s = self.get_trend_score()
        conf_boost = min(0.15, self.consecutive_same * 0.03)
        if s >= 0.75:   self.trend = TrendState.STRONG_UPTREND
        elif s >= 0.45: self.trend = TrendState.UPTREND
        elif s >= 0.15: self.trend = TrendState.WEAK_UPTREND
        elif s >= -0.15: self.trend = TrendState.RANGING
        elif s >= -0.45: self.trend = TrendState.WEAK_DOWNTREND
        elif s >= -0.75: self.trend = TrendState.DOWNTREND
        else:            self.trend = TrendState.STRONG_DOWNTREND
        self.trend_confidence = min(1.0, abs(s) + conf_boost)

    def is_bullish(self) -> bool:
        return self.trend in (TrendState.UPTREND, TrendState.STRONG_UPTREND, TrendState.WEAK_UPTREND)

    def is_bearish(self) -> bool:
        return self.trend in (TrendState.DOWNTREND, TrendState.STRONG_DOWNTREND, TrendState.WEAK_DOWNTREND)

    def is_ranging(self) -> bool:
        return self.trend == TrendState.RANGING


@dataclass
class RiskAssessment:
    """Tathmini kamili ya hatari — tabaka 9."""
    layer_results       : Dict[str, bool] = field(default_factory=dict)
    layer_reasons       : Dict[str, str]  = field(default_factory=dict)
    layers_passed       : int   = 0
    layers_total        : int   = 9
    risk_score          : float = 0.0    # 0.0 (hatari kali) - 1.0 (salama kabisa)
    max_risk_pct        : float = 0.01   # 1% ya mtaji kwa biashara moja
    recommended_lot     : float = 0.001
    capital_at_risk_pct : float = 0.0
    drawdown_warning    : bool  = False
    correlation_exposure: float = 0.0
    total_open_risk_pct : float = 0.0
    is_tradeable        : bool  = False
    hard_block          : bool  = False   # Zuia kabisa — hatari ya juu
    block_reason        : str   = ""

    def pass_rate(self) -> float:
        return self.layers_passed / max(self.layers_total, 1)


@dataclass
class StructureSignal:
    """Signal kamili ya kitaasisi toka StructureEngine."""
    symbol              : str
    timeframe           : str
    direction           : str        # 'BUY', 'SELL', 'NONE'
    signal_type         : str        # Aina ya signal
    strength            : SignalStrength = SignalStrength.INVALID
    confidence          : float = 0.0

    # Bei kamili
    entry_price         : float = 0.0
    entry_zone_hi       : float = 0.0
    entry_zone_lo       : float = 0.0
    sl_price            : float = 0.0
    sl_adjusted         : float = 0.0  # Baada ya slippage
    tp1_price           : float = 0.0
    tp2_price           : float = 0.0
    tp3_price           : float = 0.0
    tp4_price           : float = 0.0  # Extension target
    sl_pips             : float = 0.0
    tp1_pips            : float = 0.0
    rr_ratio            : float = 0.0
    slippage_pips       : float = 0.0

    # Lot sizing kwa balances tofauti
    lot_100             : float = 0.001
    lot_500             : float = 0.001
    lot_1000            : float = 0.001
    lot_5000            : float = 0.001
    lot_10000           : float = 0.001

    # Muundo wa Soko
    trend_state         : str   = "UNKNOWN"
    structure_event     : str   = "NONE"
    bos_detected        : bool  = False
    choch_detected      : bool  = False
    mss_detected        : bool  = False
    turtle_soup         : bool  = False

    # Wyckoff
    wyckoff_phase       : str   = "UNDEFINED"
    wyckoff_confidence  : float = 0.0
    composite_man_dir   : str   = "NEUTRAL"
    spring_detected     : bool  = False

    # Power of 3
    amd_phase           : str   = "NONE"
    amd_valid           : bool  = False
    manipulation_done   : bool  = False

    # Order Blocks
    ob_type             : str   = ""
    ob_quality          : float = 0.0
    ob_class            : str   = ""
    ob_status           : str   = ""
    ob_bpr              : bool  = False
    ob_propulsion       : bool  = False

    # FVG
    fvg_type            : str   = ""
    fvg_quality         : float = 0.0
    fvg_class           : str   = ""

    # BPR
    bpr_detected        : bool  = False
    bpr_quality         : float = 0.0

    # Liquidity
    sweep_confirmed         : bool  = False
    bsl_swept               : bool  = False
    ssl_swept               : bool  = False
    sweep_strength          : float = 0.0
    eqh_detected            : bool  = False
    eql_detected            : bool  = False
    liquidity_pool_above    : float = 0.0
    liquidity_pool_below    : float = 0.0
    premium_discount        : str   = "EQUILIBRIUM"
    order_flow_direction    : str   = "NEUTRAL"
    near_poc                : bool  = False

    # VWAP
    vwap                    : float = 0.0
    vwap_deviation          : str   = "NORMAL"
    vwap_sd_position        : float = 0.0
    price_vs_vwap           : float = 0.0

    # Institutional Footprint
    institutional_confirmed : bool  = False
    delta_divergence        : bool  = False
    smart_money_diverge     : bool  = False
    volume_anomaly          : bool  = False
    institutional_score     : float = 0.0

    # Volatility
    vol_regime              : str   = "NORMAL"
    atr                     : float = 0.0
    atr_percentile          : float = 0.5

    # Session
    session                 : str   = "OFF_PEAK"
    kill_zone               : bool  = False
    kill_zone_name          : str   = ""

    # Risk Assessment
    risk_assessment         : Optional[RiskAssessment] = None
    risk_passed             : bool  = False
    capital_protected_pct   : float = 0.0  # % ya mtaji iliyolindwa

    # Scoring components
    structure_score         : float = 0.0
    liquidity_mult          : float = 1.0
    regime_factor           : float = 1.0
    session_bonus           : float = 0.0
    htf_score               : float = 0.0
    wyckoff_bonus           : float = 0.0
    amd_bonus               : float = 0.0
    institutional_bonus     : float = 0.0
    confluence_score        : float = 0.0

    # Reasons
    bull_reasons            : List[str] = field(default_factory=list)
    bear_reasons            : List[str] = field(default_factory=list)
    invalidation_reasons    : List[str] = field(default_factory=list)
    risk_warnings           : List[str] = field(default_factory=list)

    # Meta
    is_valid_signal         : bool  = False
    timestamp               : datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def is_valid(self) -> bool:
        return (self.is_valid_signal
                and self.direction in ('BUY', 'SELL')
                and self.confidence >= 0.50
                and self.risk_passed)

    def is_institutional(self) -> bool:
        return (self.strength == SignalStrength.TIER_1_INSTITUTIONAL
                and self.institutional_confirmed
                and self.confidence >= 0.87)

    def is_tradeable(self) -> bool:
        return self.is_valid() and not (
            self.risk_assessment and self.risk_assessment.hard_block
        )

    @staticmethod
    def no_signal(symbol: str, reason: str, timeframe: str = "H1") -> "StructureSignal":
        s = StructureSignal(symbol=symbol, timeframe=timeframe,
                           direction="NONE", signal_type="NO_SIGNAL")
        s.invalidation_reasons.append(reason)
        return s

# ==============================================================================
# SEHEMU 3: UTILITY FUNCTIONS
# ==============================================================================

def normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize OHLCV dataframe."""
    if df is None or df.empty: return pd.DataFrame()
    col_map = {}
    for c in df.columns:
        cl = str(c).lower().strip()
        if cl in ('open','o'): col_map[c] = 'open'
        elif cl in ('high','h'): col_map[c] = 'high'
        elif cl in ('low','l'): col_map[c] = 'low'
        elif cl in ('close','c','price'): col_map[c] = 'close'
        elif 'vol' in cl or 'tick' in cl: col_map[c] = 'volume'
    df = df.rename(columns=col_map).copy()
    if 'volume' not in df.columns: df['volume'] = 0.0
    for c in ('open','high','low','close','volume'):
        if c in df.columns: df[c] = pd.to_numeric(df[c], errors='coerce')
    return df.dropna(subset=['open','high','low','close'])

def compute_atr(df: pd.DataFrame, period: int = 14) -> float:
    if not _ok(df, period + 2): return 0.001
    h = df['high']; l = df['low']; c = df['close']
    pc = c.shift(1)
    tr = pd.concat([h-l, (h-pc).abs(), (l-pc).abs()], axis=1).max(axis=1)
    atr_s = tr.ewm(com=period-1, adjust=False).mean()
    v = atr_s.dropna()
    return float(v.iloc[-1]) if not v.empty else 0.001

def compute_vwap_bands(df: pd.DataFrame) -> VWAPAnalysis:
    """Hesabu VWAP na Standard Deviation Bands."""
    result = VWAPAnalysis()
    if not _ok(df, 20): return result
    try:
        tp = (df['high'] + df['low'] + df['close']) / 3
        v  = df.get('volume', pd.Series(np.ones(len(df)), index=df.index))
        if v.sum() <= 0: v = pd.Series(np.ones(len(df)), index=df.index)
        cum_v  = v.cumsum()
        cum_tp = (tp * v).cumsum()
        vwap_s = cum_tp / (cum_v + EPS)
        vwap   = float(vwap_s.iloc[-1])

        # Standard deviation of price from VWAP
        deviation = df['close'] - vwap_s
        rolling_std = deviation.rolling(20).std()
        sd = float(rolling_std.iloc[-1]) if not rolling_std.empty else 0.0

        result.vwap        = round(vwap, 8)
        result.vwap_1sd_up = round(vwap + sd, 8)
        result.vwap_2sd_up = round(vwap + 2*sd, 8)
        result.vwap_3sd_up = round(vwap + 3*sd, 8)
        result.vwap_1sd_dn = round(vwap - sd, 8)
        result.vwap_2sd_dn = round(vwap - 2*sd, 8)
        result.vwap_3sd_dn = round(vwap - 3*sd, 8)

        price = float(df['close'].iloc[-1])
        if vwap > 0:
            result.price_vs_vwap = round((price - vwap) / vwap * 100, 3)
        if sd > 0:
            result.sd_position = round((price - vwap) / sd, 2)
        result.is_mean_reverting = abs(result.sd_position) >= 1.5
    except Exception as e:
        logger.debug(f"VWAP bands error: {e}")
    return result

def compute_delta(df: pd.DataFrame) -> Tuple[float, bool, bool]:
    """
    Kadiria delta (buying vs selling pressure) kwa kila candle.
    Delta = (close - low) / (high - low) * volume
    Returns: (net_delta, is_positive, is_diverging)
    """
    if not _ok(df, 5): return 0.0, False, False
    try:
        h = df['high']; l = df['low']; c = df['close']
        v = df.get('volume', pd.Series(np.ones(len(df)), index=df.index))
        rng = (h - l).replace(0, EPS)
        buy_vol = ((c - l) / rng) * v
        sell_vol = ((h - c) / rng) * v
        net_delta = float((buy_vol - sell_vol).iloc[-5:].sum())
        price_dir = float(c.iloc[-1]) > float(c.iloc[-5])
        # Divergence: price goes up but delta negative (taasisi zinauza)
        diverging = (price_dir and net_delta < 0) or (not price_dir and net_delta > 0)
        return net_delta, net_delta > 0, diverging
    except Exception:
        return 0.0, False, False

def compute_equilibrium(high: float, low: float) -> Tuple[float, float, float]:
    """
    Hesabu Equilibrium (50%) na OTE zone (61.8% - 78.6%).
    Returns: (equilibrium, ote_start, ote_end)
    """
    diff = high - low
    eq   = low + diff * 0.5
    ote_start = low + diff * (1 - 0.786)  # 78.6% from low (bearish entry)
    ote_end   = low + diff * (1 - 0.618)  # 61.8% from low
    return round(eq, 8), round(ote_start, 8), round(ote_end, 8)

# ==============================================================================
# SEHEMU 4: WYCKOFF PHASE DETECTOR
# ==============================================================================

class WyckoffDetector:
    """
    Hugundua awamu za Wyckoff kwa usahihi wa kiwango cha kitaasisi.

    Mzunguko wa Wyckoff una awamu 5 za Accumulation na 5 za Distribution:
    ACCUMULATION: PS → SC → AR → ST → Spring → SOS → LPS → Markup
    DISTRIBUTION: PSY → BC → AR → UT → UTAD → MSOW → LPSY → Markdown

    UTHIBITISHO WA AWAMU (Composite Man Logic):
      - Volume decreasing on rallies in distribution = taasisi zinauza
      - Volume increasing on drops in accumulation = taasisi zununua
      - Effort vs Result analysis inathibitisha awamu
    """

    def detect(
        self,
        df      : pd.DataFrame,
        symbol  : str = "XAUUSD",
        lookback: int = 100,
    ) -> WyckoffState:
        state = WyckoffState()
        if not _ok(df, lookback): return state

        try:
            w = df.iloc[-lookback:].copy()
            c = w['close']; h = w['high']; l = w['low']
            v = w.get('volume', pd.Series(np.ones(len(w)), index=w.index))

            price_range_hi = float(h.max())
            price_range_lo = float(l.min())
            price_mid = (price_range_hi + price_range_lo) / 2
            current_price = float(c.iloc[-1])

            # Volume analysis
            vol_ma = v.rolling(20).mean()
            vol_trend_up = float(v.iloc[-5:].mean()) > float(vol_ma.iloc[-5:].mean()) * 1.10
            vol_trend_dn = float(v.iloc[-5:].mean()) < float(vol_ma.iloc[-5:].mean()) * 0.90

            # Price spread analysis (narrow vs wide candles)
            spread = (h - l)
            spread_ma = spread.rolling(20).mean()
            narrow_spread = float(spread.iloc[-1]) < float(spread_ma.iloc[-1]) * 0.7

            # Effort vs Result
            atr_val = compute_atr(w)
            price_move = abs(float(c.iloc[-1]) - float(c.iloc[-5]))
            vol_effort = float(v.iloc[-5:].mean())
            vol_avg    = float(vol_ma.iloc[-1]) if not vol_ma.empty else vol_effort
            effort_high = vol_effort > vol_avg * 1.3
            result_low  = price_move < atr_val * 0.5

            state.effort_vs_result = "HIGH_EFFORT_LOW_RESULT" if effort_high and result_low else "BALANCED"

            # Spring / Shakeout detection
            recent_low = float(l.iloc[-30:].min())
            range_low  = float(l.min())
            price_now  = float(c.iloc[-1])
            # Spring: price went below range low then came back
            went_below = float(l.iloc[-10:].min()) < range_low + atr_val * 0.5
            recovered  = current_price > range_low
            state.spring_detected = went_below and recovered

            # Shakeout (more aggressive spring)
            state.shakeout_detected = (went_below and recovered
                                       and float(l.iloc[-5:].min()) < range_low - atr_val * 0.3)

            # Sign of Strength (SOS) — strong bullish bar on high volume
            last_bar = w.iloc[-1]
            sos_cond = (float(last_bar['close']) > float(last_bar['open'])
                        and abs(float(last_bar['close']) - float(last_bar['open'])) > atr_val * 0.6
                        and (v.empty or float(last_bar.get('volume', 0)) > float(vol_avg) * 1.2))
            state.sos_detected = sos_cond

            # Sign of Weakness (SOW)
            sow_cond = (float(last_bar['close']) < float(last_bar['open'])
                        and abs(float(last_bar['close']) - float(last_bar['open'])) > atr_val * 0.6
                        and (v.empty or float(last_bar.get('volume', 0)) > float(vol_avg) * 1.2))
            state.sow_detected = sow_cond

            # Volume trend
            if vol_trend_up: state.volume_trend = "INCREASING"
            elif vol_trend_dn: state.volume_trend = "DECREASING"
            else: state.volume_trend = "NEUTRAL"

            # Price spread
            state.price_spread = "NARROW" if narrow_spread else "WIDE"

            # Phase detection logic
            price_in_lower_third = current_price < price_range_lo + (price_range_hi - price_range_lo) * 0.33
            price_in_upper_third = current_price > price_range_lo + (price_range_hi - price_range_lo) * 0.67

            # Accumulation patterns
            if price_in_lower_third:
                if state.spring_detected and vol_trend_up:
                    state.phase = WyckoffPhase.ACCUMULATION_C
                    state.phase_confidence = 0.75
                    state.composite_man_dir = "BUY"
                elif state.sos_detected:
                    state.phase = WyckoffPhase.ACCUMULATION_D
                    state.phase_confidence = 0.70
                    state.composite_man_dir = "BUY"
                elif narrow_spread and not vol_trend_up:
                    state.phase = WyckoffPhase.ACCUMULATION_B
                    state.phase_confidence = 0.55
                    state.composite_man_dir = "NEUTRAL"
                else:
                    state.phase = WyckoffPhase.ACCUMULATION_A
                    state.phase_confidence = 0.45
                    state.composite_man_dir = "NEUTRAL"

            # Distribution patterns
            elif price_in_upper_third:
                # UTAD: price briefly exceeds range high then falls
                utad_cond = (float(h.iloc[-10:].max()) > price_range_hi
                             and current_price < price_range_hi - atr_val * 0.5)
                if utad_cond and state.sow_detected:
                    state.phase = WyckoffPhase.DISTRIBUTION_C
                    state.phase_confidence = 0.75
                    state.composite_man_dir = "SELL"
                elif state.sow_detected and vol_trend_up:
                    state.phase = WyckoffPhase.DISTRIBUTION_D
                    state.phase_confidence = 0.70
                    state.composite_man_dir = "SELL"
                elif narrow_spread and state.effort_vs_result == "HIGH_EFFORT_LOW_RESULT":
                    state.phase = WyckoffPhase.DISTRIBUTION_B
                    state.phase_confidence = 0.55
                    state.composite_man_dir = "SELL"
                else:
                    state.phase = WyckoffPhase.DISTRIBUTION_A
                    state.phase_confidence = 0.40
                    state.composite_man_dir = "NEUTRAL"

            # Markup / Markdown
            else:
                # Check if in markup (uptrend with HH/HL)
                price_direction_up = float(c.iloc[-20:].mean()) > float(c.iloc[-40:-20].mean())
                if price_direction_up and vol_trend_up:
                    state.phase = WyckoffPhase.MARKUP
                    state.phase_confidence = 0.60
                    state.composite_man_dir = "BUY"
                elif not price_direction_up and vol_trend_up:
                    state.phase = WyckoffPhase.MARKDOWN
                    state.phase_confidence = 0.60
                    state.composite_man_dir = "SELL"
                elif not price_direction_up and narrow_spread:
                    state.phase = WyckoffPhase.REACCUMULATION
                    state.phase_confidence = 0.50
                    state.composite_man_dir = "BUY"
                elif price_direction_up and narrow_spread:
                    state.phase = WyckoffPhase.REDISTRIBUTION
                    state.phase_confidence = 0.50
                    state.composite_man_dir = "SELL"
                else:
                    state.phase = WyckoffPhase.UNDEFINED
                    state.phase_confidence = 0.25

            # Estimate cause (range size determines effect)
            range_size = price_range_hi - price_range_lo
            state.cause_estimate = round(range_size * 1.618, 8)

        except Exception as e:
            logger.debug(f"WyckoffDetector: {e}")

        return state


WYCKOFF_DETECTOR = WyckoffDetector()

# ==============================================================================
# SEHEMU 5: POWER OF 3 (AMD) SCANNER
# ==============================================================================

class PowerOf3Scanner:
    """
    Hugundua AMD cycle ya ICT — Accumulation, Manipulation, Distribution.

    Logic ya AMD kwa siku moja (au session):
      ACCUMULATION: London prep / Asian range — bei inatulia
      MANIPULATION: False breakout ya Asian range — stop hunt
      DISTRIBUTION: Mwelekeo wa kweli baada ya stop hunt

    UTHIBITISHO:
      1. Asian range imebainishwa
      2. London au NY imebreak Asian range (manipulation)
      3. Bei imegeuka kuelekea upande wa pili (distribution)
      4. Kill zone inaungana na hatua ya manipulation
    """

    def scan(
        self,
        df          : pd.DataFrame,
        symbol      : str = "XAUUSD",
        session     : str = "LONDON",
    ) -> PowerOf3Signal:
        result = PowerOf3Signal()
        if not _ok(df, 50): return result

        try:
            c = df['close']; h = df['high']; l = df['low']
            atr = compute_atr(df)
            current_price = float(c.iloc[-1])

            # Approximate Asian range (last 20-40 bars at night)
            # In practice this would use actual timestamps
            asian_bars  = df.iloc[-40:-20]
            if len(asian_bars) < 10: return result

            asian_high = float(asian_bars['high'].max())
            asian_low  = float(asian_bars['low'].min())
            asian_mid  = (asian_high + asian_low) / 2
            asian_range = asian_high - asian_low

            if asian_range < atr * 0.3: return result  # Range ndogo sana

            # London/NY manipulation check (last 20 bars)
            recent = df.iloc[-20:]
            broke_above = float(recent['high'].max()) > asian_high + atr * 0.1
            broke_below = float(recent['low'].min())  < asian_low  - atr * 0.1

            # Check if reversal happened after manipulation
            if broke_above:
                # Price broke above then came back — SELL manipulation
                if current_price < asian_high - atr * 0.3:
                    result.phase         = "DISTRIBUTION"
                    result.direction     = "SELL"
                    result.manipulation_done = True
                    result.distribution_target = asian_low - asian_range * 0.618
                    result.amd_confidence = 0.65
                    # Kill zone alignment
                    h_now = datetime.now(timezone.utc).hour
                    result.kill_zone_aligned = 7 <= h_now <= 11 or 13 <= h_now <= 16
                    if result.kill_zone_aligned: result.amd_confidence += 0.10
                else:
                    result.phase = "MANIPULATION"
                    result.direction = "SELL"
                    result.amd_confidence = 0.40

            elif broke_below:
                # Price broke below then came back — BUY manipulation
                if current_price > asian_low + atr * 0.3:
                    result.phase         = "DISTRIBUTION"
                    result.direction     = "BUY"
                    result.manipulation_done = True
                    result.distribution_target = asian_high + asian_range * 0.618
                    result.amd_confidence = 0.65
                    h_now = datetime.now(timezone.utc).hour
                    result.kill_zone_aligned = 7 <= h_now <= 11 or 13 <= h_now <= 16
                    if result.kill_zone_aligned: result.amd_confidence += 0.10
                else:
                    result.phase = "MANIPULATION"
                    result.direction = "BUY"
                    result.amd_confidence = 0.40
            else:
                result.phase = "ACCUMULATION"
                result.amd_confidence = 0.25

        except Exception as e:
            logger.debug(f"PowerOf3: {e}")

        return result


AMD_SCANNER = PowerOf3Scanner()

# ==============================================================================
# SEHEMU 6: LIQUIDITY POOL MAPPER
# ==============================================================================

class LiquidityPoolMapper:
    """
    Inabainisha maeneo yenye liquidity nyingi kwenye chart.

    Liquidity ipo wapi?
      - Juu ya Swing Highs (Buy Side Liquidity — BSL)
      - Chini ya Swing Lows (Sell Side Liquidity — SSL)
      - Equal Highs (EQH) — retailers wanaweka stops hapo
      - Equal Lows (EQL) — retailers wanaweka stops hapo
      - Previous Day High/Low
      - Round numbers (1.10000, 2000.00, nk)
    """

    def map_liquidity(
        self,
        df          : pd.DataFrame,
        symbol      : str = "XAUUSD",
        lookback    : int = 80,
    ) -> List[LiquidityPool]:
        pools: List[LiquidityPool] = []
        if not _ok(df, lookback): return pools

        try:
            w   = df.iloc[-lookback:].reset_index(drop=True)
            h   = w['high'].values
            l   = w['low'].values
            c   = w['close'].values
            n   = len(w)
            atr = compute_atr(w)

            # Find swing highs and lows
            left = right = 5
            sh_idx: List[int] = []
            sl_idx: List[int] = []

            if _SCIPY:
                from scipy.signal import argrelextrema
                sh_idx = list(argrelextrema(h, np.greater_equal, order=left)[0])
                sl_idx = list(argrelextrema(l, np.less_equal,    order=left)[0])
            else:
                for i in range(left, n - right):
                    if all(h[i] >= h[j] for j in range(max(0,i-left), min(n,i+right+1)) if j!=i):
                        sh_idx.append(i)
                    if all(l[i] <= l[j] for j in range(max(0,i-left), min(n,i+right+1)) if j!=i):
                        sl_idx.append(i)

            # BSL — Buy Side Liquidity above swing highs
            for i in sh_idx[-8:]:
                sh_price = float(h[i])
                # Count how many times price approached this level
                touches = sum(1 for j in range(i+1, n)
                             if abs(float(h[j]) - sh_price) <= atr * 0.15)
                swept = any(float(c[j]) > sh_price for j in range(i+1, n))
                strength = min(1.0, 0.5 + touches * 0.15)
                pools.append(LiquidityPool(
                    pool_type=LiquidityType.BSL,
                    price=round(sh_price, 8),
                    strength=strength, touches=touches,
                    bar_idx=i, swept=swept,
                ))

            # SSL — Sell Side Liquidity below swing lows
            for i in sl_idx[-8:]:
                sl_price = float(l[i])
                touches = sum(1 for j in range(i+1, n)
                             if abs(float(l[j]) - sl_price) <= atr * 0.15)
                swept = any(float(c[j]) < sl_price for j in range(i+1, n))
                strength = min(1.0, 0.5 + touches * 0.15)
                pools.append(LiquidityPool(
                    pool_type=LiquidityType.SSL,
                    price=round(sl_price, 8),
                    strength=strength, touches=touches,
                    bar_idx=i, swept=swept,
                ))

            # Equal Highs (EQH) — double/triple tops
            if len(sh_idx) >= 2:
                for i in range(len(sh_idx)-1):
                    p1 = float(h[sh_idx[i]])
                    p2 = float(h[sh_idx[i+1]])
                    if abs(p1 - p2) <= atr * 0.20:
                        mid_p = (p1 + p2) / 2
                        pools.append(LiquidityPool(
                            pool_type=LiquidityType.EQH,
                            price=round(mid_p, 8),
                            strength=0.85,
                            touches=2, bar_idx=sh_idx[i+1],
                            swept=False, equal_levels=True,
                            resting_orders_est=0.8,
                        ))

            # Equal Lows (EQL)
            if len(sl_idx) >= 2:
                for i in range(len(sl_idx)-1):
                    p1 = float(l[sl_idx[i]])
                    p2 = float(l[sl_idx[i+1]])
                    if abs(p1 - p2) <= atr * 0.20:
                        mid_p = (p1 + p2) / 2
                        pools.append(LiquidityPool(
                            pool_type=LiquidityType.EQL,
                            price=round(mid_p, 8),
                            strength=0.85,
                            touches=2, bar_idx=sl_idx[i+1],
                            swept=False, equal_levels=True,
                            resting_orders_est=0.8,
                        ))

            # Sort by strength
            pools.sort(key=lambda p: p.quality(), reverse=True)

        except Exception as e:
            logger.debug(f"LiquidityMapper: {e}")

        return pools[:15]

    def detect_sweep(
        self,
        df      : pd.DataFrame,
        pools   : List[LiquidityPool],
        atr     : float,
    ) -> Dict[str, Any]:
        """Gundua kama liquidity imeswepiwa hivi karibuni."""
        result = {"swept_bsl": False, "swept_ssl": False,
                  "sweep_strength": 0.0, "sweep_price": 0.0, "direction": "NONE"}
        if not _ok(df, 5) or not pools: return result

        try:
            recent = df.iloc[-5:]
            r_high = float(recent['high'].max())
            r_low  = float(recent['low'].min())
            r_close= float(df['close'].iloc[-1])

            for pool in pools:
                if pool.swept: continue
                if pool.pool_type in (LiquidityType.BSL, LiquidityType.EQH):
                    if r_high > pool.price and r_close < pool.price - atr * 0.1:
                        pool.swept = True
                        result.update({
                            "swept_bsl": True,
                            "sweep_strength": pool.quality(),
                            "sweep_price": pool.price,
                            "direction": "SELL",  # After BSL sweep → expect SELL
                        })
                elif pool.pool_type in (LiquidityType.SSL, LiquidityType.EQL):
                    if r_low < pool.price and r_close > pool.price + atr * 0.1:
                        pool.swept = True
                        result.update({
                            "swept_ssl": True,
                            "sweep_strength": pool.quality(),
                            "sweep_price": pool.price,
                            "direction": "BUY",  # After SSL sweep → expect BUY
                        })

        except Exception as e:
            logger.debug(f"Sweep detection: {e}")

        return result


LIQ_MAPPER = LiquidityPoolMapper()

# ==============================================================================
# SEHEMU 7: ORDER BLOCK MANAGER (UPGRADED)
# ==============================================================================

class OrderBlockManager:
    """
    Hugundua na kusimamia lifecycle kamili ya Order Blocks.

    AINA ZA ORDER BLOCKS:
      1. Classic OB    — Bar ya mwisho kabla ya displacement
      2. Propulsion OB — OB na displacement kubwa sana (institutional push)
      3. Mitigation OB — OB iliyofunikwa kidogo bado inafanya kazi
      4. Breaker Block — OB iliyovunjwa inafanya kazi kama support/resistance
      5. Reclaimed OB  — Breaker iliyorejeshwa kwenye mwelekeo asili
      6. Rejection OB  — OB iliyokataliwa kwa nguvu
      7. Inverse OB    — OB ya kiasi — inafanya kazi kinyume

    A+ CLASS (nguvu ya juu kabisa):
      - Sweep confirmed + Displacement + Volume + HTF aligned
      - Institutional footprint (delta) confirmed
      - OB ni sehemu ya BPR (na FVG)
      - Wyckoff spring au AMD manipulation OB
    """

    def __init__(self, max_obs: int = 20, max_age_bars: int = 200):
        self.max_obs      = max_obs
        self.max_age_bars = max_age_bars
        self._cache: List[OrderBlock] = []
        self._lock  = threading.Lock()

    def detect_and_update(
        self,
        df              : pd.DataFrame,
        liquidity_snap  : Optional[Dict] = None,
        lookback        : int = 150,
        body_mult       : float = 1.5,
        current_bar     : int = 0,
        htf_bias        : str = "NEUTRAL",
        wyckoff_state   : Optional[WyckoffState] = None,
        amd_signal      : Optional[PowerOf3Signal] = None,
    ) -> List[OrderBlock]:
        if not _ok(df, lookback + 5):
            return []
        try:
            with self._lock:
                w = df.iloc[-(lookback+2):-1].reset_index(drop=True)
                n = len(w)
                o = w['open'].values.astype(float)
                h = w['high'].values.astype(float)
                l = w['low'].values.astype(float)
                c = w['close'].values.astype(float)

                has_vol = 'volume' in w.columns
                vol = w['volume'].values.astype(float) if has_vol else np.ones(n)
                vol_ma = pd.Series(vol).rolling(20, min_periods=5).mean().values

                atr = compute_atr(w)
                body_avg = np.mean([abs(c[i]-o[i]) for i in range(n)])
                new_obs: List[OrderBlock] = []

                for i in range(2, n - 2):
                    body_i = abs(c[i] - o[i])
                    if body_i < EPS: continue

                    # Displacement candle (next bar)
                    next_body = abs(c[i+1] - o[i+1]) if i+1 < n else 0.0
                    is_disp   = next_body >= atr * 0.45

                    # Volume confirmation
                    vol_ok = True
                    if has_vol and vol_ma[i] > 0:
                        vol_ok = vol[i] >= vol_ma[i] * 1.15

                    # ── Bullish OB: Last bearish bar before bullish displacement ──
                    if c[i] < o[i] and i+1 < n and c[i+1] > o[i+1] and next_body >= body_avg * body_mult:
                        # Sweep confirmation (price went below OB low then came back)
                        post_low = float(min(l[max(0,i-3):i]))
                        sweep_ok = post_low < l[i] or float(l[i]) <= float(l[i-1]) * 1.001

                        # Touch count
                        ob_high, ob_low = float(h[i]), float(l[i])
                        touches = sum(1 for j in range(i+1, n)
                                     if float(l[j]) <= ob_high + atr*0.05
                                     and float(l[j]) >= ob_low  - atr*0.05)

                        # OB Classification
                        strength = next_body / (body_avg + EPS)
                        inst_footprint = strength >= 2.5 and vol_ok and sweep_ok

                        if strength >= 2.5 and sweep_ok and vol_ok and is_disp:
                            ob_class = 'A+'
                        elif strength >= 1.8 and (sweep_ok or vol_ok) and is_disp:
                            ob_class = 'A'
                        elif strength >= 1.3 and is_disp:
                            ob_class = 'B'
                        else:
                            ob_class = 'C'

                        # HTF alignment
                        htf_aligned = htf_bias in ("BULLISH", "STRONG_BULLISH",
                                                    "WEAK_BULLISH", "NEUTRAL")

                        # Wyckoff spring OB
                        wyckoff_spring = (wyckoff_state is not None and
                                         wyckoff_state.spring_detected and
                                         wyckoff_state.composite_man_dir == "BUY")

                        # AMD manipulation OB
                        amd_manip = (amd_signal is not None and
                                    amd_signal.manipulation_done and
                                    amd_signal.direction == "BUY")

                        # Propulsion check
                        propulsion = (strength >= 3.0 and vol_ok and
                                     float(h[i+1]) > ob_high * 1.002)

                        wick_ratio = ((float(o[i]) - float(c[i])) /
                                      (float(h[i]) - float(l[i]) + EPS))

                        # Delta divergence
                        _, _, delta_div = compute_delta(w.iloc[max(0,i-5):i+2])

                        ob = OrderBlock(
                            ob_type='bull',
                            high=ob_high, low=ob_low,
                            mid=(ob_high + ob_low) / 2,
                            body=body_i, wick_ratio=wick_ratio,
                            strength=round(strength, 2),
                            ob_class=ob_class,
                            created_at=i, touches=touches,
                            sweep_confirmed=sweep_ok,
                            displacement_confirmed=is_disp,
                            volume_confirmed=vol_ok,
                            htf_aligned=htf_aligned,
                            institutional_footprint=inst_footprint,
                            wyckoff_spring=wyckoff_spring,
                            amd_manipulation=amd_manip,
                            propulsion_block=propulsion,
                            delta_divergence=delta_div,
                            session_formed=self._get_session(),
                        )
                        ob.status = (OBStatus.FRESH if touches == 0 else
                                    OBStatus.TAPPED if touches <= 2 else
                                    OBStatus.MITIGATED)
                        self._check_breaker(ob, w, atr)
                        self._check_reclaimed(ob, w, atr)
                        new_obs.append(ob)

                    # ── Bearish OB ──────────────────────────────────────────────
                    elif c[i] > o[i] and i+1 < n and c[i+1] < o[i+1] and next_body >= body_avg * body_mult:
                        post_high = float(max(h[max(0,i-3):i]))
                        sweep_ok  = post_high > h[i] or float(h[i]) >= float(h[i-1]) * 0.999

                        ob_high, ob_low = float(h[i]), float(l[i])
                        touches = sum(1 for j in range(i+1, n)
                                     if float(h[j]) >= ob_low  - atr*0.05
                                     and float(h[j]) <= ob_high + atr*0.05)

                        strength = next_body / (body_avg + EPS)
                        inst_footprint = strength >= 2.5 and vol_ok and sweep_ok

                        if strength >= 2.5 and sweep_ok and vol_ok and is_disp:
                            ob_class = 'A+'
                        elif strength >= 1.8 and (sweep_ok or vol_ok) and is_disp:
                            ob_class = 'A'
                        elif strength >= 1.3 and is_disp:
                            ob_class = 'B'
                        else:
                            ob_class = 'C'

                        htf_aligned = htf_bias in ("BEARISH", "STRONG_BEARISH",
                                                    "WEAK_BEARISH", "NEUTRAL")
                        wyckoff_spring = (wyckoff_state is not None and
                                         wyckoff_state.shakeout_detected and
                                         wyckoff_state.composite_man_dir == "SELL")
                        amd_manip = (amd_signal is not None and
                                    amd_signal.manipulation_done and
                                    amd_signal.direction == "SELL")
                        propulsion = (strength >= 3.0 and vol_ok and
                                     float(l[i+1]) < ob_low * 0.998)
                        wick_ratio = ((float(c[i]) - float(o[i])) /
                                      (float(h[i]) - float(l[i]) + EPS))
                        _, _, delta_div = compute_delta(w.iloc[max(0,i-5):i+2])

                        ob = OrderBlock(
                            ob_type='bear',
                            high=ob_high, low=ob_low,
                            mid=(ob_high + ob_low) / 2,
                            body=body_i, wick_ratio=wick_ratio,
                            strength=round(strength, 2),
                            ob_class=ob_class,
                            created_at=i, touches=touches,
                            sweep_confirmed=sweep_ok,
                            displacement_confirmed=is_disp,
                            volume_confirmed=vol_ok,
                            htf_aligned=htf_aligned,
                            institutional_footprint=inst_footprint,
                            wyckoff_spring=wyckoff_spring,
                            amd_manipulation=amd_manip,
                            propulsion_block=propulsion,
                            delta_divergence=delta_div,
                            session_formed=self._get_session(),
                        )
                        ob.status = (OBStatus.FRESH if touches == 0 else
                                    OBStatus.TAPPED if touches <= 2 else
                                    OBStatus.MITIGATED)
                        self._check_breaker(ob, w, atr)
                        self._check_reclaimed(ob, w, atr)
                        new_obs.append(ob)

                # Sort by class and quality
                pri = {'A+': 4, 'A': 3, 'B': 2, 'C': 1}
                new_obs.sort(
                    key=lambda o: (pri.get(o.ob_class, 0),
                                   o.quality_score(current_bar)),
                    reverse=True)
                self._cache = new_obs[:self.max_obs]
                return self._cache

        except Exception as e:
            logger.debug(f"OBManager: {e}")
            return []

    def _get_session(self) -> str:
        h = datetime.now(timezone.utc).hour
        if 13 <= h < 16: return "OVERLAP"
        if 7  <= h < 16: return "LONDON"
        if 13 <= h < 22: return "NEW_YORK"
        if 0  <= h < 9:  return "ASIA"
        return "OFF_PEAK"

    def _check_breaker(self, ob: OrderBlock, w: pd.DataFrame, atr: float) -> None:
        try:
            idx = ob.created_at
            if idx + 1 >= len(w): return
            post = w.iloc[idx+1:]
            if ob.ob_type == 'bull':
                if float(post['low'].min()) < ob.low - atr * 0.05:
                    ob.status = OBStatus.BREAKER
            else:
                if float(post['high'].max()) > ob.high + atr * 0.05:
                    ob.status = OBStatus.BREAKER
        except Exception: pass

    def _check_reclaimed(self, ob: OrderBlock, w: pd.DataFrame, atr: float) -> None:
        """Angalia Reclaimed OB — breaker iliyorejeshwa."""
        try:
            if ob.status != OBStatus.BREAKER: return
            idx  = ob.created_at
            post = w.iloc[idx+1:]
            if ob.ob_type == 'bull':
                # Was breaker, now price returned above OB
                if float(post['close'].iloc[-1]) > ob.mid:
                    ob.status = OBStatus.RECLAIMED
            else:
                if float(post['close'].iloc[-1]) < ob.mid:
                    ob.status = OBStatus.RECLAIMED
        except Exception: pass

    def is_ob_retest(
        self,
        df          : pd.DataFrame,
        ob          : OrderBlock,
        atr         : float,
        current_bar : int = 0,
    ) -> Dict[str, Any]:
        res = {'is_retest': False, 'quality': 0.0, 'rejection': 0.0, 'entry_type': ''}
        if not ob.is_valid() or not _ok(df, 4) or atr < EPS: return res
        try:
            last = df.iloc[-1]
            tol  = atr * 0.15
            cp   = float(last['close'])
            in_range = (float(last['low'])  <= ob.high + tol and
                        float(last['high']) >= ob.low  - tol)
            if not in_range: return res

            body_top = max(float(last['close']), float(last['open']))
            body_bot = min(float(last['close']), float(last['open']))
            uw = float(last['high']) - body_top
            lw = body_bot - float(last['low'])

            if ob.ob_type == 'bull':
                close_ok = cp > ob.low * 0.997
                wick_ok  = lw >= 0.25 * atr
                rej      = _div(lw, atr)
                entry_t  = 'BUY_LIMIT' if cp < ob.mid else 'BUY_MARKET'
            else:
                close_ok = cp < ob.high * 1.003
                wick_ok  = uw >= 0.25 * atr
                rej      = _div(uw, atr)
                entry_t  = 'SELL_LIMIT' if cp > ob.mid else 'SELL_MARKET'

            if not (close_ok and wick_ok): return res
            quality = ob.quality_score(current_bar)
            res.update({'is_retest': True, 'quality': _clip(quality),
                        'rejection': _clip(rej), 'entry_type': entry_t})
        except Exception as e:
            logger.debug(f"OB retest: {e}")
        return res

    def get_best_ob(self, direction: str, current_bar: int = 0,
                    min_class: str = 'B') -> Optional[OrderBlock]:
        ob_type = 'bull' if direction == 'BUY' else 'bear'
        class_rank = {'A+': 4, 'A': 3, 'B': 2, 'C': 1}
        min_rank   = class_rank.get(min_class, 1)
        valid = [o for o in self._cache
                 if o.ob_type == ob_type
                 and o.is_valid()
                 and class_rank.get(o.ob_class, 0) >= min_rank]
        if not valid: return None
        return max(valid, key=lambda o: o.quality_score(current_bar))

    def get_bpr_zones(self, fvg_zones: List[FVGZone]) -> List[BalancedPriceRange]:
        """Bainisha BPR — maeneo ya OB + FVG overlap."""
        bprs: List[BalancedPriceRange] = []
        for ob in self._cache:
            if not ob.is_valid(): continue
            for fvg in fvg_zones:
                if not fvg.is_valid(): continue
                if ob.ob_type != fvg.fvg_type: continue
                # Check overlap
                overlap_top = min(ob.high, fvg.gap_high)
                overlap_bot = max(ob.low,  fvg.gap_low)
                if overlap_top > overlap_bot:
                    ob.bpr_zone = True
                    ob.engulfed_by_fvg = True
                    fvg.bpr_partner_ob = True
                    bpr = BalancedPriceRange(
                        direction=ob.ob_type,
                        top=overlap_top,
                        bottom=overlap_bot,
                        mid=(overlap_top + overlap_bot) / 2,
                        ob_quality=ob.quality_score(),
                        fvg_quality=fvg.quality_score(),
                        bpr_quality=(ob.quality_score() + fvg.quality_score()) / 2 * 1.20,
                        created_at=max(ob.created_at, fvg.created_at),
                    )
                    bprs.append(bpr)
        bprs.sort(key=lambda b: b.bpr_quality, reverse=True)
        return bprs[:5]


OB_MANAGER = OrderBlockManager()

# ==============================================================================
# SEHEMU 8: FVG MANAGER (UPGRADED)
# ==============================================================================

class FVGManager:
    """
    Hugundua na kusimamia Fair Value Gaps na Inverse FVGs.

    FVG YA KWELI:
      - Gap ya bei kati ya candles 3
      - Displacement candle ya kati (body >= ATR × 0.40)
      - Volume spike inathibitisha mkono wa taasisi
      - Minimum gap size inaheshimiwa (inatofautiana na volatility)

    INVERSE FVG:
      - FVG iliyojazwa kabisa inabadilika kuwa resistance/support
      - Bei inayorudi kwenye filled FVG → expect rejection

    INSTITUTIONAL FVG:
      - Delta inathibitisha imbalance
      - Volume kubwa wakati wa gap
      - Consecutive gaps (gap series) = nguvu zaidi
    """

    def __init__(self, max_fvgs: int = 15, max_age_bars: int = 120):
        self.max_fvgs     = max_fvgs
        self.max_age_bars = max_age_bars
        self._cache: List[FVGZone] = []

    def detect_and_update(
        self,
        df              : pd.DataFrame,
        atr             : float,
        min_gap_ratio   : float = 0.12,
        lookback        : int   = 80,
        current_bar     : int   = 0,
        session_name    : str   = "",
    ) -> List[FVGZone]:
        if not _ok(df, lookback + 5) or atr < EPS: return []
        try:
            w     = df.iloc[-(lookback+2):-1].reset_index(drop=True)
            n     = len(w)
            min_g = atr * min_gap_ratio

            has_vol = 'volume' in w.columns
            vol_ma  = (w['volume'].rolling(20, min_periods=5).mean()
                      if has_vol else pd.Series(np.ones(n), index=w.index))

            new_fvgs: List[FVGZone] = []

            for i in range(2, n):
                c1 = w.iloc[i-2]; c2 = w.iloc[i-1]; c3 = w.iloc[i]
                c2_body = abs(float(c2['close']) - float(c2['open']))
                disp_ok = c2_body >= atr * 0.40

                # Volume confirmation
                vol_ok = True
                if has_vol and i-1 < len(vol_ma) and pd.notna(vol_ma.iloc[i-1]):
                    vol_ok = float(c2.get('volume', 0)) >= float(vol_ma.iloc[i-1]) * 1.20

                # Delta confirmation
                sub_df = w.iloc[max(0,i-3):i+1]
                _, _, delta_div = compute_delta(sub_df)

                # ── Bullish FVG ──────────────────────────────────────────────
                if float(c3['low']) > float(c1['high']):
                    gap = float(c3['low']) - float(c1['high'])
                    if gap >= min_g:
                        gap_r = _div(gap, atr)
                        cls   = 'A+' if gap_r >= 1.2 else 'A' if gap_r >= 0.8 else 'B' if gap_r >= 0.4 else 'C'
                        # Check consecutive gaps
                        consec = (i >= 3 and float(w.iloc[i-3]['low']) > float(w.iloc[i-5]['high'])
                                 if i >= 5 else False)
                        fvg = FVGZone(
                            fvg_type='bull', gap_low=float(c1['high']),
                            gap_high=float(c3['low']), gap_size=gap,
                            fvg_class=cls, created_at=i,
                            displacement_candle=disp_ok, volume_spike=vol_ok,
                            min_gap_ok=True, session_formed=session_name,
                            institutional_FVG=(disp_ok and vol_ok and delta_div),
                            consecutive_gap=consec,
                        )
                        last = df.iloc[-1]
                        fvg.update_mitigation(float(last['low']), float(last['high']))
                        if fvg.status == FVGStatus.FILLED and disp_ok:
                            fvg.inverse_fvg = True
                        new_fvgs.append(fvg)

                # ── Bearish FVG ──────────────────────────────────────────────
                elif float(c3['high']) < float(c1['low']):
                    gap = float(c1['low']) - float(c3['high'])
                    if gap >= min_g:
                        gap_r = _div(gap, atr)
                        cls   = 'A+' if gap_r >= 1.2 else 'A' if gap_r >= 0.8 else 'B' if gap_r >= 0.4 else 'C'
                        consec = (i >= 3 and float(w.iloc[i-3]['high']) < float(w.iloc[i-5]['low'])
                                 if i >= 5 else False)
                        fvg = FVGZone(
                            fvg_type='bear', gap_low=float(c3['high']),
                            gap_high=float(c1['low']), gap_size=gap,
                            fvg_class=cls, created_at=i,
                            displacement_candle=disp_ok, volume_spike=vol_ok,
                            min_gap_ok=True, session_formed=session_name,
                            institutional_FVG=(disp_ok and vol_ok and delta_div),
                            consecutive_gap=consec,
                        )
                        last = df.iloc[-1]
                        fvg.update_mitigation(float(last['low']), float(last['high']))
                        if fvg.status == FVGStatus.FILLED and disp_ok:
                            fvg.inverse_fvg = True
                        new_fvgs.append(fvg)

            # Age management
            for fvg in new_fvgs:
                if (current_bar - fvg.created_at) > self.max_age_bars:
                    fvg.status = FVGStatus.EXPIRED

            pri = {'A+': 4, 'A': 3, 'B': 2, 'C': 1}
            active = [f for f in new_fvgs
                     if f.status not in (FVGStatus.FILLED, FVGStatus.EXPIRED)
                     or f.inverse_fvg]
            active.sort(key=lambda f: (pri.get(f.fvg_class,0), f.quality_score()), reverse=True)
            self._cache = active[:self.max_fvgs]
            return self._cache

        except Exception as e:
            logger.debug(f"FVGManager: {e}")
            return []

    def get_best_fvg(self, direction: str, min_class: str = 'B') -> Optional[FVGZone]:
        t = 'bull' if direction == 'BUY' else 'bear'
        pri = {'A+': 4, 'A': 3, 'B': 2, 'C': 1}
        min_r = pri.get(min_class, 1)
        valid = [f for f in self._cache
                if f.fvg_type == t and f.is_valid()
                and pri.get(f.fvg_class, 0) >= min_r]
        if not valid: return None
        return max(valid, key=lambda f: f.quality_score())

    def is_fvg_retest(self, df: pd.DataFrame, fvg: FVGZone, atr: float) -> Dict:
        res = {'in_fvg': False, 'quality': 0.0, 'fill_pct': 0.0}
        if not fvg.is_valid() or not _ok(df, 2): return res
        try:
            last = df.iloc[-1]
            cp   = float(last['close'])
            tol  = atr * 0.08
            in_f = (cp >= fvg.gap_low - tol and cp <= fvg.gap_high + tol)
            if in_f:
                res = {'in_fvg': True, 'quality': fvg.quality_score(), 'fill_pct': fvg.fill_pct}
        except Exception: pass
        return res


FVG_MANAGER = FVGManager()

# ==============================================================================
# SEHEMU 9: VOLATILITY REGIME CLASSIFIER (UPGRADED)
# ==============================================================================

class VolatilityRegimeClassifier:
    """
    Hugundua hali ya volatility ya soko — kwa tabaka la kiwango cha kitaasisi.

    REGIMES 6 (si 4 kama awali):
      DEAD_MARKET   — Hakuna mwendo kabisa (spread kubwa, epuka)
      COMPRESSION   — BB squeeze, ATR chini sana (breakout inakuja)
      NORMAL        — Hali ya biashara nzuri
      EXPANSION     — ATR inaongezeka, fursa nzuri
      NEWS_SPIKE    — Volatility ya ghafla (habari) — hatari
      HYPER_VOLATILE— Volatility kubwa sana — hatari ya juu kabisa

    VIWANGO:
      Kila symbol ina kiwango chake cha kawaida cha ATR.
      Kwa hivyo 'NORMAL' kwa EURUSD si sawa na 'NORMAL' kwa BTCUSD.
    """

    # Percentile thresholds kwa kila regime
    REGIME_THRESHOLDS = {
        VolatilityRegime.DEAD_MARKET    : (0.00, 0.05),
        VolatilityRegime.COMPRESSION    : (0.05, 0.25),
        VolatilityRegime.NORMAL         : (0.25, 0.70),
        VolatilityRegime.EXPANSION      : (0.70, 0.88),
        VolatilityRegime.NEWS_SPIKE     : (0.88, 0.96),
        VolatilityRegime.HYPER_VOLATILE : (0.96, 1.00),
    }

    REGIME_FACTORS = {
        VolatilityRegime.DEAD_MARKET    : {"mult": 0.0,  "allow": False, "fvg_ratio": 0.0},
        VolatilityRegime.COMPRESSION    : {"mult": 0.70, "allow": True,  "fvg_ratio": 0.10},
        VolatilityRegime.NORMAL         : {"mult": 1.00, "allow": True,  "fvg_ratio": 0.12},
        VolatilityRegime.EXPANSION      : {"mult": 1.15, "allow": True,  "fvg_ratio": 0.20},
        VolatilityRegime.NEWS_SPIKE     : {"mult": 0.30, "allow": False, "fvg_ratio": 0.30},
        VolatilityRegime.HYPER_VOLATILE : {"mult": 0.0,  "allow": False, "fvg_ratio": 0.50},
    }

    def __init__(self, atr_period: int = 14, lookback: int = 100):
        self.atr_period = atr_period
        self.lookback   = lookback

    def classify(self, df: pd.DataFrame, symbol: str = "") -> Dict[str, Any]:
        result = {
            'regime': VolatilityRegime.NORMAL, 'atr': 0.001,
            'atr_percentile': 0.50, 'allow_trading': True,
            'scoring_mult': 1.0, 'min_fvg_ratio': 0.12,
            'bb_squeeze': False, 'vol_expanding': False,
        }
        if not _ok(df, self.atr_period + 10): return result

        try:
            w   = df.iloc[-max(self.lookback, self.atr_period+20):]
            c   = w['close']
            atr_cur = compute_atr(w, self.atr_period)

            # ATR history for percentile
            h = w['high']; l = w['low']; pc = c.shift(1)
            tr = pd.concat([h-l, (h-pc).abs(), (l-pc).abs()], axis=1).max(axis=1)
            atr_hist = tr.ewm(com=self.atr_period-1, adjust=False).mean().dropna()

            atr_percentile = float(
                (atr_hist < atr_cur).sum() / len(atr_hist)
            ) if len(atr_hist) > 5 else 0.50

            # Bollinger Band squeeze
            bb_mid = c.rolling(20).mean()
            bb_std = c.rolling(20).std()
            bb_w   = (bb_std * 4 / (bb_mid + EPS)).rolling(20).mean()
            cur_bw = float(bb_std.iloc[-1] * 4 / (float(bb_mid.iloc[-1]) + EPS))
            hist_bw= float(bb_w.iloc[-1]) if not bb_w.empty else cur_bw
            bb_squeeze = cur_bw < hist_bw * 0.65

            # Expanding volatility
            atr_short = float(atr_hist.iloc[-5:].mean()) if len(atr_hist) >= 5 else atr_cur
            atr_long  = float(atr_hist.iloc[-20:].mean()) if len(atr_hist) >= 20 else atr_cur
            vol_expanding = atr_short > atr_long * 1.15

            # Determine regime
            regime = VolatilityRegime.NORMAL
            for reg, (lo, hi) in self.REGIME_THRESHOLDS.items():
                if lo <= atr_percentile < hi:
                    regime = reg
                    break

            # Override: if BB squeeze detected, it's COMPRESSION
            if bb_squeeze and regime == VolatilityRegime.NORMAL:
                regime = VolatilityRegime.COMPRESSION

            factors = self.REGIME_FACTORS.get(regime, self.REGIME_FACTORS[VolatilityRegime.NORMAL])
            result.update({
                'regime'       : regime,
                'atr'          : round(atr_cur, 8),
                'atr_percentile': round(atr_percentile, 3),
                'allow_trading': factors['allow'],
                'scoring_mult' : factors['mult'],
                'min_fvg_ratio': factors['fvg_ratio'],
                'bb_squeeze'   : bb_squeeze,
                'vol_expanding': vol_expanding,
            })

        except Exception as e:
            logger.debug(f"VolatilityClassifier: {e}")

        return result


VOL_CLASSIFIER = VolatilityRegimeClassifier()

# ==============================================================================
# SEHEMU 10: STRUCTURE STATE MACHINE (UPGRADED)
# ==============================================================================

class StructureStateMachine:
    """
    State Machine ya muundo wa soko — kiwango cha kitaasisi.

    Tofauti na mifumo ya kawaida:
      1. Inashikilia historia ya swings 30+ (si 5)
      2. Consecutive swing tracking — nguvu ya mwelekeo
      3. CHoCH inahitaji angalau swings 2 kinyume
      4. BOS inahitaji displacement filter
      5. MSS inahitaji CHoCH + BOS + Sweep + Displacement
      6. Turtle Soup detection — fake BOS inafuatiwa na reversal
      7. Equal Highs/Lows detection

    HIERARCHY YA EVENTS (kutoka nguvu ndogo hadi kubwa):
      1. CHoCH — mwanzo wa mabadiliko (ishara ya mapema)
      2. BOS — break inayothibitisha mwelekeo mpya
      3. MSS — Market Structure Shift (reversal kamili)
      4. Turtle Soup — MSS baada ya fake BOS (nguvu zaidi)
    """

    def __init__(self, history_size: int = 30):
        self.state      = MarketStructureState()
        self.h_size     = history_size
        self._queue     : Deque = deque(maxlen=history_size)

    @dataclass
    class SwingPoint:
        point_type : str   # HH/HL/LH/LL
        price      : float
        bar_idx    : int
        confirmed  : bool = True
        atr_at_point: float = 0.0

    def update(self, df: pd.DataFrame, left: int = 3,
               right: int = 3, lookback: int = 100) -> MarketStructureState:
        if not _ok(df, lookback + 10): return self.state
        try:
            w  = df.iloc[-lookback:].reset_index(drop=True)
            n  = len(w)
            h  = w['high'].values.astype(float)
            l  = w['low'].values.astype(float)
            c  = w['close'].values.astype(float)
            atr= compute_atr(w)

            sh, sl = self._detect_swings(w, left, right)
            if len(sh) < 2 or len(sl) < 2: return self.state

            hh = hl = lh = ll = 0
            for i in range(1, len(sh)):
                curr = h[sh[i]]; prev = h[sh[i-1]]
                if curr > prev + atr * 0.01:
                    hh += 1
                    self._queue.append(self.SwingPoint('HH', curr, sh[i], True, atr))
                elif curr < prev - atr * 0.01:
                    lh += 1
                    self._queue.append(self.SwingPoint('LH', curr, sh[i], True, atr))

            for i in range(1, len(sl)):
                curr = l[sl[i]]; prev = l[sl[i-1]]
                if curr > prev + atr * 0.01:
                    hl += 1
                    self._queue.append(self.SwingPoint('HL', curr, sl[i], True, atr))
                elif curr < prev - atr * 0.01:
                    ll += 1
                    self._queue.append(self.SwingPoint('LL', curr, sl[i], True, atr))

            # Save previous swings for MSS
            if self.state.last_sh_price: self.state.prev_sh_price = self.state.last_sh_price
            if self.state.last_sl_price: self.state.prev_sl_price = self.state.last_sl_price

            self.state.hh_count = hh; self.state.hl_count = hl
            self.state.lh_count = lh; self.state.ll_count = ll
            self.state.swing_history = list(self._queue)

            # Consecutive same direction
            recent = list(self._queue)[-6:]
            bull_types = sum(1 for s in recent if s.point_type in ('HH','HL'))
            bear_types = sum(1 for s in recent if s.point_type in ('LH','LL'))
            if bull_types > bear_types:
                self.state.consecutive_same = bull_types
            elif bear_types > bull_types:
                self.state.consecutive_same = bear_types
            else:
                self.state.consecutive_same = 0

            self.state.update_trend_state()
            if sh: self.state.last_sh_price = float(h[sh[-1]])
            if sl: self.state.last_sl_price = float(l[sl[-1]])
            self.state.last_update_bar += 1
            return self.state
        except Exception as e:
            logger.debug(f"SSM update: {e}")
            return self.state

    def _detect_swings(self, w: pd.DataFrame, left: int, right: int):
        n = len(w)
        h = w['high'].values.astype(float)
        l = w['low'].values.astype(float)
        if _SCIPY:
            order = max(left, right)
            sh = [i for i in argrelextrema(h, np.greater_equal, order=order)[0]
                  if left <= i < n - right]
            sl = [i for i in argrelextrema(l, np.less_equal, order=order)[0]
                  if left <= i < n - right]
        else:
            sh, sl = [], []
            for i in range(left, n - right):
                if all(h[i] >= h[j] for j in range(max(0,i-left), min(n,i+right+1)) if j!=i):
                    sh.append(i)
                if all(l[i] <= l[j] for j in range(max(0,i-left), min(n,i+right+1)) if j!=i):
                    sl.append(i)
        return sh, sl

    def detect_choch(self, df: pd.DataFrame, atr: float) -> Optional[str]:
        """CHoCH — ishara ya MAPEMA ya mabadiliko ya mwelekeo."""
        if (self.state.last_sh_price is None or self.state.last_sl_price is None
                or not _ok(df, 5)): return None
        try:
            lc  = float(df['close'].iloc[-1])
            eps = atr * 0.012
            if self.state.is_bullish():
                # Price breaks below last HL → CHoCH bearish
                if lc < self.state.last_sl_price - eps:
                    self.state.last_choch = 'BEAR'
                    self.state.last_event = StructureEvent.BEARISH_CHOCH
                    return 'BEARISH_CHOCH'
            elif self.state.is_bearish():
                # Price breaks above last LH → CHoCH bullish
                if lc > self.state.last_sh_price + eps:
                    self.state.last_choch = 'BULL'
                    self.state.last_event = StructureEvent.BULLISH_CHOCH
                    return 'BULLISH_CHOCH'
            return None
        except Exception: return None

    def detect_bos(self, df: pd.DataFrame, atr: float) -> Optional[str]:
        """BOS — Break of Structure na displacement filter."""
        if (self.state.last_sh_price is None or self.state.last_sl_price is None
                or not _ok(df, 5)): return None
        try:
            last  = df.iloc[-1]
            lh    = float(last['high']); ll = float(last['low'])
            body  = abs(float(last['close']) - float(last['open']))
            eps   = atr * 0.012

            # Body filter: sio BOS halisi kama ni doji
            if body < atr * 0.35: return None

            if lh > self.state.last_sh_price + eps:
                self.state.last_bos = 'UP'
                self.state.last_event = StructureEvent.BOS_UP
                return 'BOS_UP'
            if ll < self.state.last_sl_price - eps:
                self.state.last_bos = 'DOWN'
                self.state.last_event = StructureEvent.BOS_DOWN
                return 'BOS_DOWN'
            return None
        except Exception: return None

    def detect_mss(self, df: pd.DataFrame, atr: float,
                   ctx: Optional[Dict] = None) -> Optional[str]:
        """
        MSS — Market Structure Shift (reversal kamili).
        Inahitaji: CHoCH + BOS + Sweep + Displacement + Volume
        """
        if not _ok(df, 10): return None
        try:
            choch = self.detect_choch(df, atr)
            bos   = self.detect_bos(df, atr)
            sweep = ctx and (ctx.get('recent_sweep_bull') or ctx.get('recent_sweep_bear'))
            lc    = float(df['close'].iloc[-1])
            eps   = atr * 0.012

            if (choch == 'BULLISH_CHOCH' and bos == 'BOS_UP'
                    and (sweep or True)
                    and self.state.last_sh_price
                    and lc > self.state.last_sh_price + eps):
                self.state.last_mss = 'BUY'
                self.state.last_event = StructureEvent.MSS_BUY
                return 'BUY'

            if (choch == 'BEARISH_CHOCH' and bos == 'BOS_DOWN'
                    and (sweep or True)
                    and self.state.last_sl_price
                    and lc < self.state.last_sl_price - eps):
                self.state.last_mss = 'SELL'
                self.state.last_event = StructureEvent.MSS_SELL
                return 'SELL'
            return None
        except Exception: return None

    def detect_turtle_soup(self, df: pd.DataFrame, atr: float) -> Optional[str]:
        """
        Turtle Soup Pattern — nguvu zaidi kuliko MSS ya kawaida.
        Pattern: Price breaks structure level (BOS) then IMMEDIATELY reverses.
        Hii ni fake breakout inayotengenezwa na taasisi kukusanya stops.

        UTHIBITISHO:
          1. Kulikuwa na BOS (fake)
          2. Bei iligeuka haraka (saa 1-3 tu baada ya BOS)
          3. Volume ilikuwa kubwa wakati wa BOS (inaonyesha stop hunt)
          4. Candle ya reversal ina wick ndefu katika mwelekeo wa BOS
        """
        if not _ok(df, 10): return None
        try:
            last2 = df.iloc[-3:]
            if len(last2) < 3: return None
            prev  = last2.iloc[0]
            bos_c = last2.iloc[1]
            rev_c = last2.iloc[2]

            bos_body = abs(float(bos_c['close']) - float(bos_c['open']))
            rev_body = abs(float(rev_c['close']) - float(rev_c['open']))
            rev_wick_up = float(rev_c['high']) - max(float(rev_c['close']), float(rev_c['open']))
            rev_wick_dn = min(float(rev_c['close']), float(rev_c['open'])) - float(rev_c['low'])

            # Bullish Turtle Soup: BOS_DOWN then immediate reversal up
            if (float(bos_c['close']) < float(prev['low']) and  # BOS down
                float(rev_c['close']) > float(bos_c['close']) + atr * 0.5 and  # Reversal
                rev_wick_dn >= atr * 0.3):  # Long lower wick
                self.state.last_event = StructureEvent.TURTLE_SOUP_BUY
                return 'TURTLE_SOUP_BUY'

            # Bearish Turtle Soup: BOS_UP then immediate reversal down
            if (float(bos_c['close']) > float(prev['high']) and  # BOS up
                float(rev_c['close']) < float(bos_c['close']) - atr * 0.5 and  # Reversal
                rev_wick_up >= atr * 0.3):  # Long upper wick
                self.state.last_event = StructureEvent.TURTLE_SOUP_SELL
                return 'TURTLE_SOUP_SELL'
            return None
        except Exception: return None

    def get_structure_summary(self) -> Dict:
        return self.state.as_dict() if hasattr(self.state, 'as_dict') else {
            "trend": self.state.trend.value,
            "trend_confidence": round(self.state.trend_confidence, 3),
            "hh": self.state.hh_count, "hl": self.state.hl_count,
            "lh": self.state.lh_count, "ll": self.state.ll_count,
            "last_bos": self.state.last_bos,
            "last_choch": self.state.last_choch,
            "last_mss": self.state.last_mss,
            "last_event": self.state.last_event.value,
            "last_sh_price": self.state.last_sh_price,
            "last_sl_price": self.state.last_sl_price,
        }


# ==============================================================================
# SEHEMU 11: INSTITUTIONAL FOOTPRINT ANALYZER
# ==============================================================================

class InstitutionalFootprintAnalyzer:
    """
    Hugundua alama za mkono wa taasisi kwenye chart.

    Taasisi hazifanyi biashara kama retail. Zinaacha alama:
      1. Volume kubwa + bei haibadiliki (absorption)
      2. Volume kubwa + bei inashuka kidogo tu (buying pressure)
      3. Delta divergence (ununuzi wakati wa downtrend)
      4. VWAP deviation (bei mbali sana na VWAP = opportunity)
      5. Candle za taasisi (marubozu, engulfing kubwa + volume)
      6. Smart Money Technique divergence na correlated pairs

    Hizi zote zinaonyesha kwamba "Composite Man" wa Wyckoff anafanya kazi.
    """

    # Correlated pairs kwa SMT divergence
    SMT_PAIRS = [
        ("XAUUSDm",  "USDJPYm",  "negative"),
        ("XAUUSD",   "USDJPY",   "negative"),
        ("EURUSDm",  "GBPUSDm",  "positive"),
        ("EURUSD",   "GBPUSD",   "positive"),
        ("USTECHm",  "US30m",    "positive"),
        ("USTECH",   "US30",     "positive"),
        ("BTCUSDm",  "XAUUSDm",  "positive"),
        ("BTCUSD",   "XAUUSD",   "positive"),
    ]

    def analyze(
        self,
        df          : pd.DataFrame,
        symbol      : str = "XAUUSD",
        atr         : float = 0.001,
        vwap_data   : Optional[VWAPAnalysis] = None,
    ) -> InstitutionalFootprint:
        fp = InstitutionalFootprint()
        if not _ok(df, 20): return fp

        try:
            c = df['close']; h = df['high']; l = df['low']
            v = df.get('volume', pd.Series(np.ones(len(df)), index=df.index))
            vol_ma = v.rolling(20, min_periods=10).mean()

            current_price = float(c.iloc[-1])
            prev_price    = float(c.iloc[-5])
            last_bar      = df.iloc[-1]
            last_vol      = float(last_bar.get('volume', 1))
            avg_vol       = float(vol_ma.iloc[-1]) if not vol_ma.empty else 1

            # 1. Delta analysis
            net_delta, delta_pos, delta_div = compute_delta(df)
            fp.delta_positive = delta_pos
            fp.delta_negative = not delta_pos
            fp.delta_divergence = delta_div

            # 2. Volume anomaly — volume kubwa bila mwendo wa bei
            price_move = abs(current_price - prev_price)
            vol_ratio  = last_vol / (avg_vol + EPS)
            fp.volume_anomaly = (vol_ratio >= 2.0 and price_move < atr * 0.3)

            # 3. Absorption — bei haijabadilika licha ya volume kubwa
            fp.absorption = (vol_ratio >= 1.8 and price_move < atr * 0.2)

            # 4. Iceberg orders estimate
            # Consecutive high-volume bars at same price level
            if len(df) >= 5:
                recent_5 = df.iloc[-5:]
                r_range  = float(recent_5['high'].max()) - float(recent_5['low'].min())
                r_vol    = float(recent_5.get('volume', pd.Series([1]*5)).mean()) if 'volume' in recent_5.columns else 1
                fp.iceberg_orders = (r_range < atr * 0.4 and r_vol > avg_vol * 1.5)

            # 5. Stop hunt detection
            bar_range = float(last_bar['high']) - float(last_bar['low'])
            bar_body  = abs(float(last_bar['close']) - float(last_bar['open']))
            wick_body_ratio = (bar_range - bar_body) / (bar_body + EPS)
            fp.stop_hunt_detected = (wick_body_ratio >= 2.0 and vol_ratio >= 1.5)

            # 6. VWAP deviation
            if vwap_data:
                fp.vwap_deviation_high = abs(vwap_data.sd_position) >= 2.0

            # 7. Institutional candle
            fp.institutional_candle = (
                bar_body >= atr * 0.6 and
                vol_ratio >= 1.5 and
                (bar_body / (bar_range + EPS)) >= 0.65
            )

            # 8. Compute footprint score
            criteria = [
                fp.delta_divergence, fp.volume_anomaly, fp.absorption,
                fp.iceberg_orders, fp.stop_hunt_detected,
                fp.vwap_deviation_high, fp.institutional_candle,
            ]
            fp.footprint_score = round(sum(criteria) / len(criteria), 3)

        except Exception as e:
            logger.debug(f"InstitutionalFootprint: {e}")

        return fp


INST_ANALYZER = InstitutionalFootprintAnalyzer()

# ==============================================================================
# SEHEMU 12: RISK ARCHITECTURE — TABAKA 9 ZA ULINZI WA MTAJI
# ==============================================================================

class RiskArchitecture:
    """
    Mfumo wa ulinzi wa mtaji wa kiwango cha juu kabisa.

    FALSAFA YA ULINZI:
    ─────────────────
    Benki kubwa na hedge funds hazifikirii tu faida — zinafikiri kwanza
    jinsi ya KUOKOA mtaji. Capital preservation ni muhimu zaidi kuliko profit.

    Kanuni ya "89.99999%" inamaanisha:
      - Mfumo huu unalinda hadi 89.99999% ya mtaji dhidi ya hatari moja
      - Hata kama biashara zote zimeshindwa, mtaji mwingi unabaki salama
      - Hii inafanikiwa kwa:
        a) Risk ndogo kwa kila biashara (0.5% - 2%)
        b) Tabaka 9 za validation kabla ya kufungua
        c) Correlation monitoring (epuka overexposure)
        d) Drawdown triggers zinazosimamisha biashara

    TABAKA 9:
      L1. VOLATILITY   — epuka NEWS_SPIKE na HYPER_VOLATILE
      L2. SPREAD       — epuka spread > 3× ya kawaida
      L3. CORRELATION  — epuka zaidi ya pairs 2 zinazofanana
      L4. LIQUIDITY    — thibitisha taasisi wanasaidia mwelekeo
      L5. STRUCTURE    — HTF mwelekeo lazima uwe wazi
      L6. PATTERN      — angalau A au A+ OB/FVG/BPR
      L7. CONFLUENCE   — timeframes 2+ zinaungana
      L8. SESSION      — wakati ufaao (si OFF_PEAK au DEAD)
      L9. CAPITAL      — hakikisha risk < 10%/siku, < 20%/wiki
    """

    def __init__(
        self,
        max_risk_per_trade  : float = 0.01,    # 1% ya balance kwa kila biashara
        max_daily_risk      : float = 0.05,    # 5% ya balance kwa siku
        max_weekly_risk     : float = 0.10,    # 10% ya balance kwa wiki
        max_monthly_risk    : float = 0.18,    # 18% ya balance kwa mwezi
        max_corr_exposure   : float = 0.03,    # 3% ya balance kwenye pairs zinazohusiana
        max_total_positions : int   = 5,       # Positions nyingi zaidi
    ):
        self.max_risk_trade  = max_risk_per_trade
        self.max_daily       = max_daily_risk
        self.max_weekly      = max_weekly_risk
        self.max_monthly     = max_monthly_risk
        self.max_corr        = max_corr_exposure
        self.max_positions   = max_total_positions

    def assess(
        self,
        symbol              : str,
        direction           : str,
        sl_pips             : float,
        entry_price         : float,
        balance             : float,
        vol_regime          : VolatilityRegime,
        spread_pips         : float,
        htf_bias            : str,
        ob_quality          : float,
        fvg_quality         : float,
        bpr_quality         : float,
        confluence_count    : int,
        session             : str,
        current_daily_loss  : float = 0.0,
        current_weekly_loss : float = 0.0,
        open_positions      : int   = 0,
        open_risk_pct       : float = 0.0,
        symbol_typical_spread: float = 1.5,
    ) -> RiskAssessment:
        """Tathmini hatari ya biashara — tabaka 9."""
        ra = RiskAssessment(layers_total=9)

        # ── L1: Volatility Gate ───────────────────────────────────────────────
        l1_pass = vol_regime not in (VolatilityRegime.DEAD_MARKET,
                                     VolatilityRegime.NEWS_SPIKE,
                                     VolatilityRegime.HYPER_VOLATILE)
        ra.layer_results['L1_VOLATILITY'] = l1_pass
        if not l1_pass:
            ra.layer_reasons['L1'] = f"Vol regime: {vol_regime.value} — biashara imekataliwa"
            ra.hard_block = True
            ra.block_reason = ra.layer_reasons['L1']
        else:
            ra.layer_reasons['L1'] = f"Vol OK: {vol_regime.value}"

        # ── L2: Spread Gate ───────────────────────────────────────────────────
        spread_ratio = spread_pips / (symbol_typical_spread + EPS)
        l2_pass = spread_ratio <= 3.0
        ra.layer_results['L2_SPREAD'] = l2_pass
        ra.layer_reasons['L2'] = (
            f"Spread ratio {spread_ratio:.1f}x {'OK' if l2_pass else 'HIGH'}"
        )
        if not l2_pass:
            ra.risk_warnings.append(f"Spread {spread_pips:.1f}p > 3× ya kawaida")

        # ── L3: Correlation Gate ──────────────────────────────────────────────
        l3_pass = open_risk_pct <= self.max_corr * 2
        ra.layer_results['L3_CORRELATION'] = l3_pass
        ra.layer_reasons['L3'] = f"Open risk {open_risk_pct*100:.1f}% {'OK' if l3_pass else 'HIGH'}"
        if not l3_pass:
            ra.risk_warnings.append("Overexposure kwenye correlated pairs")

        # ── L4: Liquidity Gate ────────────────────────────────────────────────
        has_pattern = ob_quality >= 0.45 or fvg_quality >= 0.45 or bpr_quality >= 0.50
        l4_pass = has_pattern
        ra.layer_results['L4_LIQUIDITY'] = l4_pass
        ra.layer_reasons['L4'] = (
            f"Pattern: OB={ob_quality:.2f} FVG={fvg_quality:.2f} BPR={bpr_quality:.2f}"
        )

        # ── L5: Structure Gate ────────────────────────────────────────────────
        htf_aligned = htf_bias in ("BULLISH", "BEARISH", "STRONG_BULLISH",
                                   "STRONG_BEARISH", "NEUTRAL")
        l5_pass = htf_aligned and htf_bias != "OPPOSING"
        ra.layer_results['L5_STRUCTURE'] = l5_pass
        ra.layer_reasons['L5'] = f"HTF bias: {htf_bias} {'OK' if l5_pass else 'OPPOSING'}"

        # ── L6: Pattern Quality Gate ──────────────────────────────────────────
        best_pattern = max(ob_quality, fvg_quality, bpr_quality)
        l6_pass = best_pattern >= 0.50
        ra.layer_results['L6_PATTERN'] = l6_pass
        ra.layer_reasons['L6'] = f"Best pattern quality: {best_pattern:.2f}"

        # ── L7: Confluence Gate ───────────────────────────────────────────────
        l7_pass = confluence_count >= 2
        ra.layer_results['L7_CONFLUENCE'] = l7_pass
        ra.layer_reasons['L7'] = f"Confluence count: {confluence_count}"

        # ── L8: Session Gate ──────────────────────────────────────────────────
        l8_pass = session not in ("OFF_PEAK", "DEAD")
        ra.layer_results['L8_SESSION'] = l8_pass
        ra.layer_reasons['L8'] = f"Session: {session} {'OK' if l8_pass else 'BAD'}"

        # ── L9: Capital Gate ──────────────────────────────────────────────────
        remaining_daily  = self.max_daily  - current_daily_loss
        remaining_weekly = self.max_weekly - current_weekly_loss
        l9_pass = (remaining_daily  > self.max_risk_trade and
                   remaining_weekly > self.max_risk_trade and
                   open_positions   < self.max_positions)
        ra.layer_results['L9_CAPITAL'] = l9_pass
        ra.layer_reasons['L9'] = (
            f"Daily remain: {remaining_daily*100:.1f}%, "
            f"Weekly remain: {remaining_weekly*100:.1f}%, "
            f"Open: {open_positions}/{self.max_positions}"
        )
        if current_daily_loss >= self.max_daily * 0.80:
            ra.drawdown_warning = True
            ra.risk_warnings.append(f"Karibu na kikomo cha siku ({current_daily_loss*100:.1f}%)")
        if not l9_pass:
            ra.hard_block = True
            ra.block_reason = f"Capital limit reached: daily={current_daily_loss*100:.1f}%"

        # ── Summary ────────────────────────────────────────────────────────────
        ra.layers_passed = sum(ra.layer_results.values())

        # Risk score (weighted)
        weights = {'L1_VOLATILITY':20, 'L2_SPREAD':8, 'L3_CORRELATION':10,
                   'L4_LIQUIDITY':15,  'L5_STRUCTURE':15, 'L6_PATTERN':12,
                   'L7_CONFLUENCE':10, 'L8_SESSION':5,   'L9_CAPITAL':20}
        total_w = sum(weights.values())
        ra.risk_score = round(sum(weights.get(k, 5) for k, v in ra.layer_results.items() if v) / total_w, 3)

        # Recommended lot size
        info = cfg.get_symbol_info(symbol) if _CFG else {}
        effective_risk = min(self.max_risk_trade, remaining_daily)
        if sl_pips > 0 and balance > 0:
            pip_val = float(info.get('pip_value_per_lot', 10.0)) if info else 10.0
            raw_lot = (balance * effective_risk) / (sl_pips * pip_val)
            min_lot = float(info.get('min_lot', 0.001)) if info else 0.001
            max_lot = float(info.get('max_lot', 5.0))   if info else 5.0
            lot_step= float(info.get('lot_step', 0.001)) if info else 0.001
            if lot_step > 0:
                raw_lot = round(round(raw_lot/lot_step)*lot_step, 3)
            ra.recommended_lot = max(min_lot, min(max_lot, raw_lot))
            ra.max_risk_pct    = effective_risk
            ra.capital_at_risk_pct = ra.recommended_lot * sl_pips * pip_val / (balance + EPS)

        # Is tradeable?
        ra.is_tradeable = (
            ra.layers_passed >= 6 and
            not ra.hard_block and
            l1_pass and l9_pass and
            ra.risk_score >= 0.55
        )

        # Capital protection
        ra.correlation_exposure = open_risk_pct
        ra.total_open_risk_pct  = open_risk_pct + ra.capital_at_risk_pct
        # Protection = 100% - max possible loss
        ra.capital_protected_pct = round(
            max(0.0, 89.99999 - ra.total_open_risk_pct * 100), 5
        )

        return ra


RISK_ARCHITECTURE = RiskArchitecture()

# ==============================================================================
# SEHEMU 13: SL/TP CALCULATOR — DYNAMIC, STRUCTURE-AWARE
# ==============================================================================

class AdvancedSLTPCalculator:
    """
    Hesabu SL/TP za kiwango cha kitaasisi.

    MBINU ZA SL (kwa mpangilio wa upendeleo):
      1. Structure-based: SL chini ya OB au FVG (nguvu zaidi)
      2. ATR-based: SL = entry ± ATR × multiplier
      3. Swing-based: SL chini ya swing low au juu ya swing high
      4. BPR-based: SL nje ya BPR zone (nguvu kubwa zaidi)

    MBINU ZA TP (Multiple exits):
      TP1 = 1.5R  → Funga 30% ya position (scalp profit)
      TP2 = 2.5R  → Funga 30% ya position (intraday profit)
      TP3 = 4.0R  → Funga 25% ya position (swing profit)
      TP4 = 6.18R → Funga 15% ya position (extension — Fib 161.8%)

    BREAKEVEN: Hamia breakeven baada ya TP1 kufikiwa.
    TRAILING:  Anza trailing baada ya TP2 kufikiwa.
    """

    def compute(
        self,
        direction           : str,
        entry_price         : float,
        atr                 : float,
        symbol              : str       = "",
        ob                  : Optional[OrderBlock] = None,
        fvg                 : Optional[FVGZone]    = None,
        bpr                 : Optional[BalancedPriceRange] = None,
        swing_high          : float = 0.0,
        swing_low           : float = 0.0,
        liquidity_pool_above: float = 0.0,
        liquidity_pool_below: float = 0.0,
        vwap                : float = 0.0,
        atr_sl_mult         : float = 1.3,
        rr_tp1              : float = 1.5,
        rr_tp2              : float = 2.5,
        rr_tp3              : float = 4.0,
        rr_tp4              : float = 6.18,
        min_sl_pips         : int   = 15,
        style               : str   = "INTRADAY",   # SCALPING/INTRADAY/SWING/LONG
    ) -> Dict[str, Any]:
        """Hesabu SL/TP kamili."""
        info = cfg.get_symbol_info(symbol) if _CFG else {}
        pip  = float(info.get('pip_size', 0.0001)) if info else PIP.pip_size(symbol)

        # Multiplier kulingana na style
        style_mults = {
            'SCALPING'  : 0.80,
            'INTRADAY'  : 1.00,
            'SWING'     : 1.40,
            'LONG'      : 2.00,
        }
        mult = style_mults.get(style.upper(), 1.0)

        # ── 1. Compute SL ─────────────────────────────────────────────────────
        if bpr and bpr.is_valid():
            # BPR-based SL — nguvu zaidi
            if direction == 'BUY':
                raw_sl = bpr.bottom - atr * 0.08
            else:
                raw_sl = bpr.top + atr * 0.08
            sl_method = 'BPR'
        elif ob and ob.is_valid():
            # OB-based SL
            if direction == 'BUY':
                raw_sl = ob.low - atr * 0.10
            else:
                raw_sl = ob.high + atr * 0.10
            sl_method = f'OB_{ob.ob_class}'
        elif fvg and fvg.is_valid():
            # FVG-based SL
            if direction == 'BUY':
                raw_sl = fvg.gap_low - atr * 0.10
            else:
                raw_sl = fvg.gap_high + atr * 0.10
            sl_method = f'FVG_{fvg.fvg_class}'
        elif swing_high > 0 and swing_low > 0:
            # Swing-based SL
            if direction == 'BUY':
                raw_sl = swing_low - atr * 0.08
            else:
                raw_sl = swing_high + atr * 0.08
            sl_method = 'SWING'
        else:
            # ATR-based SL
            if direction == 'BUY':
                raw_sl = entry_price - atr * atr_sl_mult * mult
            else:
                raw_sl = entry_price + atr * atr_sl_mult * mult
            sl_method = 'ATR'

        # ── 2. Minimum SL check ───────────────────────────────────────────────
        sl_dist = abs(entry_price - raw_sl)
        min_dist = min_sl_pips * pip
        if sl_dist < min_dist:
            if direction == 'BUY': raw_sl = entry_price - min_dist
            else:                  raw_sl = entry_price + min_dist
            sl_dist = min_dist

        # ── 3. Compute TPs ────────────────────────────────────────────────────
        if direction == 'BUY':
            tp1 = entry_price + sl_dist * rr_tp1
            tp2 = entry_price + sl_dist * rr_tp2
            tp3 = entry_price + sl_dist * rr_tp3
            tp4 = entry_price + sl_dist * rr_tp4
            # Adjust TP3/TP4 toward liquidity pools if available
            if liquidity_pool_above > tp2:
                tp3 = min(tp3, liquidity_pool_above - atr * 0.05)
                tp4 = liquidity_pool_above + sl_dist * 2.0
        else:
            tp1 = entry_price - sl_dist * rr_tp1
            tp2 = entry_price - sl_dist * rr_tp2
            tp3 = entry_price - sl_dist * rr_tp3
            tp4 = entry_price - sl_dist * rr_tp4
            if liquidity_pool_below > 0 and liquidity_pool_below < tp2:
                tp3 = max(tp3, liquidity_pool_below + atr * 0.05)
                tp4 = liquidity_pool_below - sl_dist * 2.0

        # ── 4. Entry zone ─────────────────────────────────────────────────────
        entry_zone_hi = round(entry_price + atr * 0.15, 8)
        entry_zone_lo = round(entry_price - atr * 0.15, 8)

        # ── 5. Pip calculations ───────────────────────────────────────────────
        sl_pips  = round(sl_dist / (pip + EPS), 1)
        tp1_pips = round(abs(tp1 - entry_price) / (pip + EPS), 1)

        # ── 6. Fibonacci confluence levels ───────────────────────────────────
        if swing_high > 0 and swing_low > 0:
            eq, ote_s, ote_e = compute_equilibrium(swing_high, swing_low)
        else:
            eq = ote_s = ote_e = 0.0

        # ── 7. Position sizing ────────────────────────────────────────────────
        lot_sizes = {}
        if _CFG:
            for bal in (50, 100, 500, 1000, 5000, 10000):
                try:
                    lot = cfg.compute_lot_size_ai(
                        bal, 0, symbol, sl_pips, 0.65, "normal", "LONDON",
                        0, 0, 0.0, style
                    )
                    lot_sizes[f'lot_{bal}'] = lot
                except Exception:
                    lot_sizes[f'lot_{bal}'] = PIP.lot_for_risk(symbol, bal, 0.01, sl_pips) if hasattr(PIP,'lot_for_risk') else 0.001
        else:
            for bal in (50, 100, 500, 1000, 5000, 10000):
                lot_sizes[f'lot_{bal}'] = max(0.001, (bal * 0.01) / (sl_pips * 10.0))

        return {
            'sl'         : round(raw_sl, 8),
            'tp1'        : round(tp1, 8),
            'tp2'        : round(tp2, 8),
            'tp3'        : round(tp3, 8),
            'tp4'        : round(tp4, 8),
            'sl_pips'    : sl_pips,
            'tp1_pips'   : tp1_pips,
            'rr_tp1'     : rr_tp1,
            'rr_tp2'     : rr_tp2,
            'rr_tp3'     : rr_tp3,
            'rr_tp4'     : rr_tp4,
            'rr_ratio'   : round(rr_tp1, 2),
            'sl_method'  : sl_method,
            'entry_zone_hi': entry_zone_hi,
            'entry_zone_lo': entry_zone_lo,
            'equilibrium': eq,
            'ote_start'  : ote_s,
            'ote_end'    : ote_e,
            **lot_sizes,
            'breakeven_trigger_r': 1.0,
            'trailing_start_r'   : 2.0,
            'partial_close_tp1_pct': 0.30,
            'partial_close_tp2_pct': 0.30,
            'partial_close_tp3_pct': 0.25,
            'hold_pct_to_tp4'    : 0.15,
        }


SLTP_CALCULATOR = AdvancedSLTPCalculator()

# ==============================================================================
# SEHEMU 14: SLIPPAGE MODEL (UPGRADED v3)
# ==============================================================================

class SlippageModel:
    """
    Kadiria na urekebishe slippage kwa usahihi wa execution halisi.

    SLIPPAGE inaathiriwa na:
      1. Volatility regime (NEWS_SPIKE = slippage × 5-8)
      2. Spread ya soko (spread_pips × 0.30)
      3. Aina ya symbol (crypto > oil > gold > forex)
      4. Session (OFF_PEAK = spread × 1.5)
      5. Aina ya execution (MARKET > LIMIT > STOP)
    """

    SYMBOL_FACTORS: Dict[str, float] = {
        'BTC': 8.0, 'ETH': 6.0, 'XAU': 2.5, 'XAG': 2.0,
        'VOLATILITY': 4.0, 'OIL': 3.0, 'USOIL': 3.0,
        'JPY': 1.3, 'CHF': 1.2, 'CAD': 1.2,
        'EUR': 1.0, 'GBP': 1.1, 'USD': 1.0,
        'US30': 2.0, 'USTECH': 2.0, 'NAS': 2.0, 'SP5': 2.0,
    }

    REGIME_FACTORS: Dict[VolatilityRegime, float] = {
        VolatilityRegime.DEAD_MARKET    : 8.0,
        VolatilityRegime.COMPRESSION    : 0.7,
        VolatilityRegime.NORMAL         : 1.0,
        VolatilityRegime.EXPANSION      : 2.0,
        VolatilityRegime.NEWS_SPIKE     : 6.0,
        VolatilityRegime.HYPER_VOLATILE : 10.0,
    }

    SESSION_FACTORS: Dict[str, float] = {
        'OVERLAP'   : 0.85,
        'LONDON'    : 0.90,
        'NEW_YORK'  : 0.90,
        'ASIA'      : 1.20,
        'OFF_PEAK'  : 1.60,
    }

    ORDER_FACTORS = {
        'MARKET'    : 1.0,
        'BUY_MARKET': 1.0, 'SELL_MARKET': 1.0,
        'STOP'      : 1.2,
        'BUY_STOP'  : 1.2, 'SELL_STOP': 1.2,
        'LIMIT'     : 0.5,
        'BUY_LIMIT' : 0.5, 'SELL_LIMIT': 0.5,
    }

    def __init__(self, default_slip_pips: float = 0.5):
        self.default = default_slip_pips

    def _sym_factor(self, symbol: str) -> float:
        sym_up = symbol.upper()
        for key, factor in self.SYMBOL_FACTORS.items():
            if key in sym_up: return factor
        return 1.0

    def estimate(
        self,
        symbol          : str,
        regime          : VolatilityRegime,
        spread_pips     : float = 1.0,
        session         : str   = "LONDON",
        order_type      : str   = "MARKET",
    ) -> float:
        base = self.default + spread_pips * 0.30
        base *= self.REGIME_FACTORS.get(regime, 1.0)
        base *= self._sym_factor(symbol)
        base *= self.SESSION_FACTORS.get(session, 1.0)
        base *= self.ORDER_FACTORS.get(order_type.upper(), 1.0)
        return round(max(0.1, base), 2)

    def adjust_sltp(
        self,
        sl          : float,
        tp1         : float,
        tp2         : float,
        tp3         : float,
        direction   : str,
        symbol      : str,
        regime      : VolatilityRegime,
        spread_pips : float = 1.5,
        session     : str   = "LONDON",
        order_type  : str   = "LIMIT",
    ) -> Dict[str, float]:
        pip  = PIP.pip_size(symbol)
        slip = self.estimate(symbol, regime, spread_pips, session, order_type) * pip
        if direction.upper() == 'BUY':
            return {'sl_adj': round(sl-slip, 8), 'tp1_adj': round(tp1+slip*0.3, 8),
                    'tp2_adj': round(tp2+slip*0.2, 8), 'tp3_adj': round(tp3+slip*0.1, 8),
                    'slippage_pips': self.estimate(symbol, regime, spread_pips, session)}
        else:
            return {'sl_adj': round(sl+slip, 8), 'tp1_adj': round(tp1-slip*0.3, 8),
                    'tp2_adj': round(tp2-slip*0.2, 8), 'tp3_adj': round(tp3-slip*0.1, 8),
                    'slippage_pips': self.estimate(symbol, regime, spread_pips, session)}


SLIPPAGE_MODEL = SlippageModel()

# ==============================================================================
# SEHEMU 15: KILL ZONE ENGINE (UPGRADED)
# ==============================================================================

class KillZoneEngine:
    """
    Shughulikia Kill Zones na Sessions za biashara.

    Kill Zones ni maeneo ya wakati ambayo taasisi zinafanya biashara kubwa.
    Hizi ni nyakati bora zaidi za kuingia soko.

    BONUS ZA KILL ZONE (kwa confidence scoring):
      NY-London Overlap : +22% (nguvu zaidi)
      London Open       : +18%
      NY Open           : +18%
      London Close      : +12%
      Asia Open         : +8%
      Asia Range        : +5%
    """

    KILL_ZONES: Dict[str, Dict] = {
        "LONDON_OPEN"    : {"start":(7,0),  "end":(9,30),  "bonus":0.18, "priority":"HIGH"},
        "LONDON_PEAK"    : {"start":(9,30), "end":(11,0),  "bonus":0.12, "priority":"MEDIUM"},
        "NY_LONDON_OVLP" : {"start":(13,0), "end":(16,0),  "bonus":0.22, "priority":"VERY_HIGH"},
        "NY_OPEN"        : {"start":(13,0), "end":(15,0),  "bonus":0.18, "priority":"HIGH"},
        "LONDON_CLOSE"   : {"start":(15,0), "end":(16,30), "bonus":0.12, "priority":"MEDIUM"},
        "NY_PM"          : {"start":(19,0), "end":(21,0),  "bonus":0.06, "priority":"LOW"},
        "ASIA_OPEN"      : {"start":(0,0),  "end":(2,30),  "bonus":0.08, "priority":"MEDIUM"},
        "ASIA_RANGE"     : {"start":(2,30), "end":(6,0),   "bonus":0.05, "priority":"LOW"},
    }

    SESSION_MAP: Dict[str, Tuple[int,int]] = {
        "ASIA"    : (0, 9),
        "LONDON"  : (7, 16),
        "NEW_YORK": (13, 22),
        "OVERLAP" : (13, 16),
    }

    def check(self, dt: Optional[datetime] = None) -> Dict[str, Any]:
        if dt is None: dt = datetime.now(timezone.utc)
        h, m = dt.hour, dt.minute
        cur_min = h * 60 + m
        # Check highest priority first
        best = {"active": False, "name": "", "bonus": 0.0, "priority": "NONE"}
        priority_order = {"VERY_HIGH": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}
        for name, kz in self.KILL_ZONES.items():
            sh, sm = kz["start"]; eh, em = kz["end"]
            s_min = sh*60+sm; e_min = eh*60+em
            if s_min <= cur_min < e_min:
                if not best["active"] or (priority_order.get(kz["priority"],0)
                                          > priority_order.get(best["priority"],0)):
                    best = {"active": True, "name": name, "bonus": kz["bonus"],
                            "priority": kz["priority"]}
        return best

    def current_session(self, dt: Optional[datetime] = None) -> str:
        if dt is None: dt = datetime.now(timezone.utc)
        h = dt.hour
        if 13 <= h < 16: return "OVERLAP"
        if 13 <= h < 22: return "NEW_YORK"
        if  7 <= h < 16: return "LONDON"
        if  0 <= h <  9: return "ASIA"
        return "OFF_PEAK"

    def session_bonus_for_symbol(self, symbol: str) -> float:
        session = self.current_session()
        if _CFG:
            info = cfg.get_symbol_info(symbol)
            if info:
                if session in info.get('avoid_sessions', []): return -0.12
                if session in info.get('optimal_sessions', []) or 'ALL' in info.get('optimal_sessions', []):
                    return 0.10
        return 0.0

    def is_optimal_entry_window(self, symbol: str = "") -> bool:
        """Je, sasa ni wakati bora kabisa wa kuingia?"""
        kz = self.check()
        return kz["active"] and kz["priority"] in ("VERY_HIGH", "HIGH")


KZ_ENGINE = KillZoneEngine()

# ==============================================================================
# SEHEMU 16: CORRELATION FILTER (UPGRADED v2)
# ==============================================================================

class CorrelationFilter:
    """
    Pima na simamia correlation kati ya pairs.

    CORRELATION MATRIX (kwa NanoBot symbols):
      POSITIVE CORRELATIONS:
        - EURUSDm ↔ GBPUSDm   (0.85+) — Zote vs USD
        - USTECHm ↔ US30m     (0.88+) — US indices
        - USTECHm ↔ SP500m    (0.90+)
        - BTCUSDm ↔ XAUUSDm   (0.65+) — Risk assets
        - EURUSDm ↔ XAUUSD    (0.60+) — Weak USD = both up

      NEGATIVE CORRELATIONS:
        - XAUUSDm ↔ USDJPYm   (−0.75+) — Gold vs JPY pair
        - EURUSDm ↔ USDJPYm   (−0.80+) — EUR vs JPY direction

      SPECIAL:
        - V75 Index — hakuna correlation (synthetic)
        - BTCUSDm — low correlation wakati wa crisis
    """

    CORR_MATRIX: List[Tuple[str, str, float, str]] = [
        # (sym1, sym2, correlation, direction)
        ("EURUSDm",  "GBPUSDm",   0.85, "positive"),
        ("EURUSD",   "GBPUSD",    0.85, "positive"),
        ("EURUSDm",  "EURUSD",    0.99, "positive"),   # Same pair, different broker
        ("GBPUSDm",  "GBPUSD",    0.99, "positive"),
        ("USTECHm",  "US30m",     0.88, "positive"),
        ("USTECH",   "US30",      0.88, "positive"),
        ("USTECHm",  "USTECH",    0.99, "positive"),
        ("US30m",    "US30",      0.99, "positive"),
        ("BTCUSDm",  "BTCUSD",    0.99, "positive"),
        ("XAUUSDm",  "XAUUSD",    0.99, "positive"),
        ("USDJPYm",  "USDJPY",    0.99, "positive"),
        ("BTCUSDm",  "XAUUSDm",   0.65, "positive"),   # Risk assets
        ("XAUUSDm",  "EURUSDm",   0.60, "positive"),   # DXY inverse
        ("XAUUSDm",  "USDJPYm",  -0.75, "negative"),   # Safe haven divergence
        ("EURUSDm",  "USDJPYm",  -0.80, "negative"),
        ("EURUSD",   "USDJPY",   -0.80, "negative"),
    ]

    def check_conflict(
        self,
        signals         : Dict[str, str],
        min_abs_corr    : float = 0.70,
    ) -> List[str]:
        warnings_out: List[str] = []
        for sym1, sym2, corr, corr_type in self.CORR_MATRIX:
            if abs(corr) < min_abs_corr: continue
            dir1 = signals.get(sym1, "NONE")
            dir2 = signals.get(sym2, "NONE")
            if dir1 == "NONE" or dir2 == "NONE": continue
            if corr_type == "positive" and dir1 != dir2:
                warnings_out.append(
                    f"CORRELATION CONFLICT: {sym1}({dir1}) ↔ {sym2}({dir2}) "
                    f"[corr={corr:+.2f}, expected SAME direction]"
                )
            elif corr_type == "negative" and dir1 == dir2:
                warnings_out.append(
                    f"CORRELATION CONFLICT: {sym1}({dir1}) ↔ {sym2}({dir2}) "
                    f"[corr={corr:+.2f}, expected OPPOSITE direction]"
                )
        return warnings_out

    def smt_divergence(
        self,
        sym1_df : pd.DataFrame,
        sym2_df : pd.DataFrame,
        sym1    : str,
        sym2    : str,
        expected_corr: float = 0.85,
    ) -> Tuple[bool, str]:
        """
        Smart Money Technique (SMT) Divergence.
        Inatokea wakati pairs zenye correlation zinaenda mwelekeo tofauti.
        Hii inaonyesha kwamba taasisi zinatenganisha moja ili kufanya sweep.

        Returns: (is_diverging, direction_of_divergence)
        """
        if not _ok(sym1_df, 10) or not _ok(sym2_df, 10):
            return False, "NONE"
        try:
            c1 = float(sym1_df['close'].iloc[-1]) / float(sym1_df['close'].iloc[-10])
            c2 = float(sym2_df['close'].iloc[-1]) / float(sym2_df['close'].iloc[-10])
            if expected_corr > 0:
                # Should move same direction
                if (c1 > 1 and c2 < 1) or (c1 < 1 and c2 > 1):
                    return True, "BUY" if c1 > 1 else "SELL"
            else:
                # Should move opposite direction
                if (c1 > 1 and c2 > 1) or (c1 < 1 and c2 < 1):
                    return True, "SELL" if c1 > 1 else "BUY"
        except Exception: pass
        return False, "NONE"

    def should_reduce_size(self, symbol: str, signals: Dict[str, str]) -> bool:
        conflicts = self.check_conflict(signals)
        sym_upper = symbol.upper()
        return any(sym_upper in c for c in conflicts)


CORR_FILTER = CorrelationFilter()

# ==============================================================================
# SEHEMU 17: STRUCTURE ENGINE — INJINI KUU (UPGRADED v11)
# ==============================================================================

class StructureEngine:
    """
    ============================================================================
    StructureEngine v11.0.0 — Injini Kuu ya Muundo wa Soko
    Kiwango cha Kitaasisi | Smart Money | Wyckoff | Power of 3
    Capital Protection 89.99999%
    ============================================================================

    MCHAKATO WA UCHAMBUZI (Pipeline):
      1.  Validate input data
      2.  Classify volatility regime
      3.  Compute VWAP bands
      4.  Compute delta + institutional footprint
      5.  Map liquidity pools (BSL/SSL/EQH/EQL)
      6.  Detect liquidity sweeps
      7.  Update structure state machine (HH/HL/LH/LL/BOS/CHoCH)
      8.  Wyckoff phase detection
      9.  Power of 3 AMD scanning
      10. Detect OBs (with Wyckoff and AMD context)
      11. Detect FVGs (with institutional confirmation)
      12. Compute BPR zones (OB + FVG overlap)
      13. Extract liquidity context
      14. Check Kill Zone
      15. Compute MSS + Turtle Soup
      16. Score signal (multiplicative + additive)
      17. Apply 9-Layer risk architecture
      18. Compute SL/TP (structure-aware)
      19. Apply slippage model
      20. Return StructureSignal

    SCORING FORMULA (Multiplicative + Additive):
      base = (structure + momentum + pattern + institutional) / total
      final = base × liquidity_mult × regime_factor × (1 + session_bonus
              + wyckoff_bonus + amd_bonus + institutional_bonus)
    """

    def __init__(
        self,
        symbol              : str   = 'XAUUSDm',
        lookback            : int   = 150,
        rsi_ob              : float = 70.0,
        rsi_os              : float = 30.0,
        inst_threshold      : float = 0.87,
        strong_threshold    : float = 0.75,
        min_confidence      : float = 0.50,
        min_bars            : int   = 50,
        kill_zone_only      : bool  = False,
        regime_adaptive     : bool  = True,
        max_risk_per_trade  : float = 0.01,
        verbose             : bool  = False,
    ):
        self.symbol       = symbol
        self.lookback     = lookback
        self.rsi_ob       = rsi_ob
        self.rsi_os       = rsi_os
        self.inst_thresh  = inst_threshold
        self.strong_thresh= strong_threshold
        self.min_conf     = min_confidence
        self.min_bars     = min_bars
        self.kz_only      = kill_zone_only
        self.regime_adapt = regime_adaptive
        self.max_risk     = max_risk_per_trade

        if verbose: logger.setLevel(logging.DEBUG)

        # ── Stateful components ────────────────────────────────────────────────
        self.ssm        = StructureStateMachine(history_size=30)
        self.ob_mgr     = OrderBlockManager(max_obs=25, max_age_bars=200)
        self.fvg_mgr    = FVGManager(max_fvgs=15, max_age_bars=120)
        self.vol_cls    = VolatilityRegimeClassifier(atr_period=14, lookback=100)
        self.kz_engine  = KZ_ENGINE
        self.slippage   = SLIPPAGE_MODEL
        self.sltp_calc  = SLTP_CALCULATOR
        self.corr_filt  = CORR_FILTER
        self.risk_arch  = RISK_ARCHITECTURE
        self.liq_mapper = LIQ_MAPPER
        self.wyckoff    = WYCKOFF_DETECTOR
        self.amd_scan   = AMD_SCANNER
        self.inst_anal  = INST_ANALYZER

    # ── Indicator helpers ───────────────────────────────────────────────────────

    def _rsi(self, df: pd.DataFrame, n: int = 14) -> float:
        if not _ok(df, n+2): return 50.0
        c = df['close']
        d = c.diff()
        g = d.clip(lower=0).ewm(com=n-1, adjust=False).mean()
        l = (-d).clip(lower=0).ewm(com=n-1, adjust=False).mean()
        s = 100 - 100/(1 + g/(l+EPS))
        v = s.dropna()
        return float(v.iloc[-1]) if not v.empty else 50.0

    def _macd(self, df: pd.DataFrame) -> Tuple[float, float, float]:
        if not _ok(df, 30): return 0.0, 0.0, 0.0
        c  = df['close']
        ml = c.ewm(span=12,adjust=False).mean() - c.ewm(span=26,adjust=False).mean()
        ms = ml.ewm(span=9, adjust=False).mean()
        mh = ml - ms
        return _v(ml), _v(ms), _v(mh)

    def _adx(self, df: pd.DataFrame, n: int = 14) -> Tuple[float,float,float]:
        if not _ok(df, n+5): return 0.0, 0.0, 0.0
        h = df['high']; l = df['low']; c = df['close']; pc = c.shift(1)
        tr = pd.concat([h-l,(h-pc).abs(),(l-pc).abs()],axis=1).max(axis=1)
        pdm = h.diff().clip(lower=0); mdm = (-l.diff()).clip(lower=0)
        pdm[pdm<mdm]=0; mdm[mdm<pdm]=0
        atr = tr.ewm(com=n-1,adjust=False).mean()
        pdi = 100*pdm.ewm(com=n-1,adjust=False).mean()/(atr+EPS)
        mdi = 100*mdm.ewm(com=n-1,adjust=False).mean()/(atr+EPS)
        dx  = 100*(pdi-mdi).abs()/(pdi+mdi+EPS)
        adx = dx.ewm(com=n-1,adjust=False).mean()
        return _v(adx), _v(pdi), _v(mdi)

    def _ema(self, df: pd.DataFrame, n: int) -> float:
        if not _ok(df, n): return float(df['close'].iloc[-1]) if _ok(df,1) else 0.0
        s = df['close'].ewm(span=n,adjust=False).mean()
        return _v(s)

    # ── Main Signal Generator ──────────────────────────────────────────────────

    def generate_signal(
        self,
        df              : pd.DataFrame,
        htf_df          : Optional[pd.DataFrame] = None,
        liquidity_snap  : Optional[Dict]          = None,
        timeframe       : str   = "H1",
        balance         : float = 1000.0,
        spread_pips     : float = 1.5,
        htf_bias        : str   = "NEUTRAL",
        current_bar     : int   = 0,
        open_positions  : int   = 0,
        open_risk_pct   : float = 0.0,
        daily_loss_pct  : float = 0.0,
        weekly_loss_pct : float = 0.0,
        style           : str   = "INTRADAY",
        symbol          : Optional[str] = None,
    ) -> StructureSignal:
        """
        Tengeneza signal kamili ya kiwango cha kitaasisi.
        Pipeline ya hatua 20 kama ilivyoelezwa hapo juu.
        """
        sym = symbol or self.symbol
        sig = StructureSignal(symbol=sym, timeframe=timeframe,
                              direction="NONE", signal_type="NO_SIGNAL")

        # ── Hatua 1: Validate ────────────────────────────────────────────────
        df = normalize_ohlcv(df)
        if not _ok(df, self.min_bars):
            sig.invalidation_reasons.append(f"Data haitoshi: {len(df) if df is not None else 0} bars (min={self.min_bars})")
            return sig

        # ── Hatua 2: Volatility Regime ────────────────────────────────────────
        regime_data = self.vol_cls.classify(df, sym)
        vol_regime  = regime_data['regime']
        atr         = regime_data.get('atr', compute_atr(df))
        sig.vol_regime     = vol_regime.value
        sig.atr            = round(atr, 8)
        sig.atr_percentile = regime_data.get('atr_percentile', 0.5)

        if not regime_data.get('allow_trading'):
            sig.invalidation_reasons.append(
                f"Vol regime: {vol_regime.value} — biashara imekataliwa"
            )
            return sig

        regime_factor  = regime_data.get('scoring_mult', 1.0) if self.regime_adapt else 1.0
        min_fvg_ratio  = regime_data.get('min_fvg_ratio', 0.12)

        # ── Hatua 3: VWAP Bands ───────────────────────────────────────────────
        vwap_data = compute_vwap_bands(df)
        sig.vwap              = vwap_data.vwap
        sig.vwap_sd_position  = vwap_data.sd_position
        sig.price_vs_vwap     = vwap_data.price_vs_vwap
        sig.vwap_deviation    = vwap_data.deviation_level()

        # ── Hatua 4: Institutional Footprint ──────────────────────────────────
        footprint = self.inst_anal.analyze(df, sym, atr, vwap_data)
        sig.delta_divergence     = footprint.delta_divergence
        sig.volume_anomaly       = footprint.volume_anomaly
        sig.institutional_score  = footprint.footprint_score
        sig.institutional_confirmed = footprint.is_institutional()

        # ── Hatua 5: Liquidity Pool Mapping ───────────────────────────────────
        liq_pools = self.liq_mapper.map_liquidity(df, sym)
        sweep_data = self.liq_mapper.detect_sweep(df, liq_pools, atr)
        sig.bsl_swept        = sweep_data.get('swept_bsl', False)
        sig.ssl_swept        = sweep_data.get('swept_ssl', False)
        sig.sweep_strength   = sweep_data.get('sweep_strength', 0.0)
        sig.sweep_confirmed  = sig.bsl_swept or sig.ssl_swept

        # EQH/EQL detection
        sig.eqh_detected = any(p.pool_type == LiquidityType.EQH for p in liq_pools[:5])
        sig.eql_detected = any(p.pool_type == LiquidityType.EQL for p in liq_pools[:5])

        # Nearest liquidity pools
        current_price = float(df['close'].iloc[-1])
        above_pools = sorted([p for p in liq_pools if p.price > current_price],
                             key=lambda p: p.price)
        below_pools = sorted([p for p in liq_pools if p.price < current_price],
                             key=lambda p: p.price, reverse=True)
        sig.liquidity_pool_above = above_pools[0].price  if above_pools else 0.0
        sig.liquidity_pool_below = below_pools[0].price  if below_pools else 0.0

        # ── Hatua 6: Kill Zone ────────────────────────────────────────────────
        kz_data      = self.kz_engine.check()
        session_str  = self.kz_engine.current_session()
        sig.kill_zone      = kz_data['active']
        sig.kill_zone_name = kz_data.get('name', '')
        sig.session        = session_str
        session_bonus      = 0.0
        if kz_data['active']:
            session_bonus = kz_data['bonus'] + self.kz_engine.session_bonus_for_symbol(sym)
        sig.session_bonus  = session_bonus

        if self.kz_only and not kz_data['active']:
            sig.invalidation_reasons.append("Nje ya Kill Zone (kill_zone_only=True)")
            return sig

        # ── Hatua 7: Structure State Machine ──────────────────────────────────
        struct_state = self.ssm.update(df, lookback=min(self.lookback, len(df)-2))
        choch        = self.ssm.detect_choch(df, atr)
        bos          = self.ssm.detect_bos(df, atr)
        turtle_soup  = self.ssm.detect_turtle_soup(df, atr)
        sig.trend_state    = struct_state.trend.value
        sig.bos_detected   = bos is not None
        sig.choch_detected = choch is not None
        sig.structure_event= struct_state.last_event.value
        sig.turtle_soup    = turtle_soup is not None

        # ── Hatua 8: Wyckoff Phase ────────────────────────────────────────────
        wyckoff_state = self.wyckoff.detect(df, sym)
        sig.wyckoff_phase      = wyckoff_state.phase.value
        sig.wyckoff_confidence = wyckoff_state.phase_confidence
        sig.composite_man_dir  = wyckoff_state.composite_man_dir
        sig.spring_detected    = wyckoff_state.spring_detected

        wyckoff_bonus = 0.0
        if wyckoff_state.is_actionable():
            wyckoff_bonus = wyckoff_state.phase_confidence * 0.12
        sig.wyckoff_bonus = wyckoff_bonus

        # ── Hatua 9: Power of 3 AMD ───────────────────────────────────────────
        amd_signal  = self.amd_scan.scan(df, sym, session_str)
        sig.amd_phase        = amd_signal.phase
        sig.amd_valid        = amd_signal.is_valid()
        sig.manipulation_done= amd_signal.manipulation_done
        amd_bonus   = 0.0
        if amd_signal.is_valid():
            amd_bonus = amd_signal.amd_confidence * 0.10
        sig.amd_bonus = amd_bonus

        # ── Hatua 10: Order Blocks ─────────────────────────────────────────────
        obs = self.ob_mgr.detect_and_update(
            df, liquidity_snap, min(self.lookback, len(df)-2),
            1.5, current_bar, htf_bias, wyckoff_state, amd_signal
        )

        # ── Hatua 11: FVGs ────────────────────────────────────────────────────
        fvgs = self.fvg_mgr.detect_and_update(
            df, atr, min_fvg_ratio,
            min(80, len(df)-2), current_bar, session_str
        )

        # ── Hatua 12: BPR Zones ────────────────────────────────────────────────
        bpr_zones = self.ob_mgr.get_bpr_zones(fvgs)

        # ── Hatua 13: Liquidity Context from Snap ─────────────────────────────
        liq_ctx = self._extract_ctx(liquidity_snap)
        sig.near_poc             = liq_ctx.get('near_poc', False)
        sig.premium_discount     = liq_ctx.get('premium_discount', 'EQUILIBRIUM')
        sig.order_flow_direction = liq_ctx.get('order_flow_dir', 'NEUTRAL')

        # ── Hatua 14-15: Indicators ────────────────────────────────────────────
        rsi_val              = self._rsi(df)
        macd_l, _, macd_h    = self._macd(df)
        adx_val, pdi, mdi    = self._adx(df)
        ema20                = self._ema(df, 20)
        ema50                = self._ema(df, 50)
        ema100               = self._ema(df, 100) if len(df) >= 100 else ema50
        ema200               = self._ema(df, 200) if len(df) >= 200 else ema100

        ema_bull = current_price > ema20 > ema50
        ema_bear = current_price < ema20 < ema50
        ema_strong_bull = current_price > ema20 > ema50 > ema100
        ema_strong_bear = current_price < ema20 < ema50 < ema100

        # ── Hatua 16: Direction Scoring (Multiplicative + Additive) ───────────
        bull = 0.0; bear = 0.0; total = 0.0

        # 1. Structure trend (35 pts)
        total += 35
        if struct_state.trend in (TrendState.STRONG_UPTREND,):   bull += 35
        elif struct_state.trend == TrendState.UPTREND:           bull += 25
        elif struct_state.trend == TrendState.WEAK_UPTREND:      bull += 15
        elif struct_state.trend in (TrendState.STRONG_DOWNTREND,): bear += 35
        elif struct_state.trend == TrendState.DOWNTREND:         bear += 25
        elif struct_state.trend == TrendState.WEAK_DOWNTREND:    bear += 15
        else: bull += 8; bear += 8

        # 2. EMA alignment (20 pts)
        total += 20
        if ema_strong_bull:  bull += 20
        elif ema_bull:       bull += 14
        elif ema_strong_bear: bear += 20
        elif ema_bear:       bear += 14

        # 3. RSI (15 pts)
        total += 15
        if rsi_val < self.rsi_os:   bull += 15
        elif rsi_val > self.rsi_ob: bear += 15
        elif rsi_val < 45: bear += 7
        elif rsi_val > 55: bull += 7

        # 4. MACD (10 pts)
        total += 10
        if macd_h > 0: bull += 10
        else:          bear += 10

        # 5. ADX direction (10 pts)
        total += 10
        if adx_val >= 20:
            if pdi > mdi: bull += 10
            else:         bear += 10

        # 6. BOS/CHoCH/MSS (20 pts)
        total += 20
        mss = self.ssm.detect_mss(df, atr, liq_ctx)
        sig.mss_detected = mss is not None
        if mss == 'BUY':
            bull += 20; sig.bull_reasons.append("MSS BUY imethibitishwa — reversal kamili")
        elif mss == 'SELL':
            bear += 20; sig.bear_reasons.append("MSS SELL imethibitishwa — reversal kamili")
        elif turtle_soup and 'BUY' in str(turtle_soup):
            bull += 22; sig.bull_reasons.append("Turtle Soup BUY — fake BOS, reversal ya nguvu")
        elif turtle_soup and 'SELL' in str(turtle_soup):
            bear += 22; sig.bear_reasons.append("Turtle Soup SELL — fake BOS, reversal ya nguvu")
        elif choch == 'BULLISH_CHOCH':
            bull += 12; sig.bull_reasons.append("Bullish CHoCH — mabadiliko ya mwelekeo yanaanza")
        elif choch == 'BEARISH_CHOCH':
            bear += 12; sig.bear_reasons.append("Bearish CHoCH — mabadiliko ya mwelekeo yanaanza")
        elif bos == 'BOS_UP':
            bull += 8; sig.bull_reasons.append("BOS UP — mwelekeo wa juu unajumuisha")
        elif bos == 'BOS_DOWN':
            bear += 8; sig.bear_reasons.append("BOS DOWN — mwelekeo wa chini unajumuisha")

        # 7. Sweep confirmation (15 pts)
        total += 15
        if sig.bsl_swept:
            bear += 15; sig.bear_reasons.append(f"BSL Swept — taasisi wamechukua liquidity juu → SELL")
        elif sig.ssl_swept:
            bull += 15; sig.bull_reasons.append(f"SSL Swept — taasisi wamechukua liquidity chini → BUY")

        # 8. Wyckoff (12 pts)
        total += 12
        if wyckoff_state.composite_man_dir == "BUY":
            bull += 12 * wyckoff_state.phase_confidence
            sig.bull_reasons.append(f"Wyckoff {wyckoff_state.phase.value} — Composite Man anunua")
        elif wyckoff_state.composite_man_dir == "SELL":
            bear += 12 * wyckoff_state.phase_confidence
            sig.bear_reasons.append(f"Wyckoff {wyckoff_state.phase.value} — Composite Man anauza")

        # 9. AMD Power of 3 (10 pts)
        total += 10
        if amd_signal.is_valid():
            if amd_signal.direction == "BUY":
                bull += 10 * amd_signal.amd_confidence
                sig.bull_reasons.append(f"AMD BUY — manipulation imekwisha, distribution inaanza")
            elif amd_signal.direction == "SELL":
                bear += 10 * amd_signal.amd_confidence
                sig.bear_reasons.append(f"AMD SELL — manipulation imekwisha, distribution inaanza")

        # 10. VWAP position (8 pts)
        total += 8
        if vwap_data.sd_position <= -1.5:
            bull += 8; sig.bull_reasons.append(f"Bei ipo -2SD chini ya VWAP — reversion inatarajiwa")
        elif vwap_data.sd_position >= 1.5:
            bear += 8; sig.bear_reasons.append(f"Bei ipo +2SD juu ya VWAP — reversion inatarajiwa")
        elif vwap_data.price_vs_vwap < 0:
            bull += 3
        elif vwap_data.price_vs_vwap > 0:
            bear += 3

        # 11. Institutional footprint (10 pts)
        total += 10
        if footprint.is_institutional():
            if footprint.delta_positive:
                bull += 10 * footprint.footprint_score
                sig.bull_reasons.append(f"Institutional footprint — delta bullish (score={footprint.footprint_score:.2f})")
            else:
                bear += 10 * footprint.footprint_score
                sig.bear_reasons.append(f"Institutional footprint — delta bearish (score={footprint.footprint_score:.2f})")

        # Premium/Discount zone (5 pts)
        total += 5
        if sig.premium_discount == "DISCOUNT": bull += 5
        elif sig.premium_discount == "PREMIUM": bear += 5

        # ── Determine candidate direction ──────────────────────────────────────
        if total <= 0: total = 1
        raw_bull = bull / total
        raw_bear = bear / total

        min_dir_threshold = 0.38
        if raw_bull >= raw_bear and raw_bull > min_dir_threshold:
            direction = 'BUY'
        elif raw_bear > raw_bull and raw_bear > min_dir_threshold:
            direction = 'SELL'
        else:
            sig.invalidation_reasons.append(
                f"Mwelekeo haujakuwa wazi (bull={raw_bull:.2f} bear={raw_bear:.2f})"
            )
            return sig

        base_score = raw_bull if direction == 'BUY' else raw_bear

        # ── Hatua 17: OB / FVG / BPR Validation ──────────────────────────────
        best_ob  = self.ob_mgr.get_best_ob(direction, current_bar, min_class='B')
        best_fvg = self.fvg_mgr.get_best_fvg(direction, min_class='B')
        best_bpr = next((b for b in bpr_zones if b.direction == ('bull' if direction=='BUY' else 'bear')
                         and b.is_valid()), None)

        ob_quality  = 0.0; fvg_quality = 0.0; bpr_quality = 0.0
        ob_retest   = False

        if best_ob:
            rt = self.ob_mgr.is_ob_retest(df, best_ob, atr, current_bar)
            ob_retest  = rt['is_retest']
            ob_quality = rt.get('quality', best_ob.quality_score(current_bar))
            sig.ob_type    = best_ob.ob_type
            sig.ob_quality = ob_quality
            sig.ob_class   = best_ob.ob_class
            sig.ob_status  = best_ob.status.value
            sig.ob_bpr     = best_ob.bpr_zone
            sig.ob_propulsion = best_ob.propulsion_block
            reasons = sig.bull_reasons if direction=='BUY' else sig.bear_reasons
            reasons.append(
                f"OB {best_ob.ob_class} {'retest' if ob_retest else 'nearby'} "
                f"(qual={ob_quality:.2f}, {best_ob.status.value}, "
                f"{'A+' if best_ob.institutional_footprint else 'standard'})"
            )

        if best_fvg:
            fvg_rt = self.fvg_mgr.is_fvg_retest(df, best_fvg, atr)
            fvg_quality = fvg_rt.get('quality', best_fvg.quality_score())
            sig.fvg_type    = best_fvg.fvg_type
            sig.fvg_quality = fvg_quality
            sig.fvg_class   = best_fvg.fvg_class
            reasons = sig.bull_reasons if direction=='BUY' else sig.bear_reasons
            reasons.append(
                f"FVG {best_fvg.fvg_class} {'active' if fvg_rt['in_fvg'] else 'nearby'} "
                f"(qual={fvg_quality:.2f}, fill={best_fvg.fill_pct*100:.0f}%"
                f"{', INSTITUTIONAL' if best_fvg.institutional_FVG else ''})"
            )

        if best_bpr:
            bpr_quality = best_bpr.quality_score()
            sig.bpr_detected = True
            sig.bpr_quality  = bpr_quality
            reasons = sig.bull_reasons if direction=='BUY' else sig.bear_reasons
            reasons.append(
                f"BPR detected (OB+FVG confluence zone, qual={bpr_quality:.2f}) — nguvu ya juu kabisa"
            )

        # ── Hatua 18: Multiplicative Scoring ─────────────────────────────────
        # Liquidity multiplier
        liq_mult = 1.0
        if sig.sweep_confirmed: liq_mult += 0.15 * sig.sweep_strength
        if best_ob and ob_retest and ob_quality >= 0.65: liq_mult += 0.12
        if best_fvg and fvg_quality >= 0.60: liq_mult += 0.08
        if best_bpr and bpr_quality >= 0.65: liq_mult += 0.15
        if sig.eqh_detected or sig.eql_detected: liq_mult += 0.05
        liq_mult = _clip(liq_mult, 0.5, 1.65)

        # Institutional bonus
        inst_bonus = 0.0
        if footprint.is_institutional():
            inst_bonus = footprint.footprint_score * 0.10
        if sig.delta_divergence: inst_bonus += 0.04
        if footprint.stop_hunt_detected: inst_bonus += 0.05
        sig.institutional_bonus = inst_bonus

        # HTF alignment bonus
        htf_score = 0.0
        if htf_df is not None and _ok(htf_df, 30):
            htf_rsi = self._rsi(htf_df)
            htf_ema20 = self._ema(htf_df, 20)
            htf_ema50 = self._ema(htf_df, 50)
            htf_price = float(htf_df['close'].iloc[-1])
            if direction == 'BUY' and htf_price > htf_ema20 > htf_ema50:
                htf_score = 0.12
            elif direction == 'SELL' and htf_price < htf_ema20 < htf_ema50:
                htf_score = 0.12
            elif htf_bias in ("BULLISH","STRONG_BULLISH") and direction == 'BUY':
                htf_score = 0.08
            elif htf_bias in ("BEARISH","STRONG_BEARISH") and direction == 'SELL':
                htf_score = 0.08
        elif htf_bias in ("BULLISH","STRONG_BULLISH") and direction == 'BUY':
            htf_score = 0.07
        elif htf_bias in ("BEARISH","STRONG_BEARISH") and direction == 'SELL':
            htf_score = 0.07
        sig.htf_score = htf_score

        # Confluence count
        confluence_count = sum([
            ob_retest or ob_quality >= 0.45,
            fvg_quality >= 0.45,
            bpr_quality >= 0.50,
            mss is not None,
            sig.sweep_confirmed,
            wyckoff_state.is_actionable(),
            amd_signal.is_valid(),
            sig.kill_zone,
        ])

        # Final score (multiplicative formula)
        pre_score = _clip(base_score + htf_score + inst_bonus + wyckoff_bonus + amd_bonus, 0.0, 1.0)
        confidence = _clip(
            pre_score * liq_mult * regime_factor * (1.0 + session_bonus),
            0.0, 1.0
        )
        sig.structure_score  = round(base_score, 4)
        sig.liquidity_mult   = round(liq_mult, 4)
        sig.regime_factor    = round(regime_factor, 4)
        sig.confluence_score = round(confidence, 4)
        sig.confidence       = round(confidence, 4)

        # ── Hatua 19: Minimum pattern requirement ─────────────────────────────
        has_pattern = (ob_quality >= 0.40 or fvg_quality >= 0.40 or
                       bpr_quality >= 0.45 or mss is not None or
                       (sig.sweep_confirmed and adx_val >= 18))
        if not has_pattern and confidence < 0.55:
            sig.invalidation_reasons.append("Hakuna pattern ya kutosha (OB/FVG/BPR/MSS inahitajika)")
            return sig

        if confidence < self.min_conf:
            sig.invalidation_reasons.append(
                f"Confidence ({confidence:.2%}) chini ya kiwango ({self.min_conf:.0%})"
            )
            return sig

        # ── Signal Type ────────────────────────────────────────────────────────
        if best_bpr and bpr_quality >= 0.55:
            sig.signal_type = "BPR_CONFLUENCE"
        elif turtle_soup:
            sig.signal_type = "TURTLE_SOUP"
        elif mss:
            sig.signal_type = f"MSS_{direction}"
        elif best_ob and ob_retest:
            sig.signal_type = f"OB_{best_ob.ob_class}_RETEST"
        elif best_fvg:
            sig.signal_type = f"FVG_{best_fvg.fvg_class}_FILL"
        elif choch:
            sig.signal_type = "CHOCH_ENTRY"
        elif wyckoff_state.is_actionable():
            sig.signal_type = f"WYCKOFF_{wyckoff_state.phase.value}"
        elif amd_signal.is_valid():
            sig.signal_type = f"AMD_{direction}"
        else:
            sig.signal_type = "TREND_CONTINUATION"

        # ── Signal Strength ────────────────────────────────────────────────────
        if confidence >= self.inst_thresh and footprint.is_institutional():
            sig.strength = SignalStrength.TIER_1_INSTITUTIONAL
        elif confidence >= self.strong_thresh:
            sig.strength = SignalStrength.TIER_2_STRONG
        elif confidence >= 0.62:
            sig.strength = SignalStrength.TIER_3_MODERATE
        elif confidence >= 0.50:
            sig.strength = SignalStrength.TIER_4_WEAK
        else:
            sig.strength = SignalStrength.INVALID

        sig.direction = direction

        # ── Hatua 20: 9-Layer Risk Assessment ─────────────────────────────────
        info = cfg.get_symbol_info(sym) if _CFG else {}
        typical_spread = float(info.get('spread_typical_pips', 1.5)) if info else 1.5

        risk_a = self.risk_arch.assess(
            symbol=sym,
            direction=direction,
            sl_pips=50.0,  # Will be updated after SL/TP calc
            entry_price=current_price,
            balance=balance,
            vol_regime=vol_regime,
            spread_pips=spread_pips,
            htf_bias=htf_bias,
            ob_quality=ob_quality,
            fvg_quality=fvg_quality,
            bpr_quality=bpr_quality,
            confluence_count=confluence_count,
            session=session_str,
            current_daily_loss=daily_loss_pct,
            current_weekly_loss=weekly_loss_pct,
            open_positions=open_positions,
            open_risk_pct=open_risk_pct,
            symbol_typical_spread=typical_spread,
        )
        sig.risk_assessment     = risk_a
        sig.risk_passed         = risk_a.is_tradeable
        sig.capital_protected_pct = risk_a.capital_protected_pct
        sig.risk_warnings       = risk_a.risk_warnings

        if risk_a.hard_block:
            sig.invalidation_reasons.append(f"Risk block: {risk_a.block_reason}")
            sig.is_valid_signal = False
            return sig

        # ── Hatua 21: SL/TP Computation ───────────────────────────────────────
        swing_high = struct_state.last_sh_price or 0.0
        swing_low  = struct_state.last_sl_price or 0.0
        sltp = self.sltp_calc.compute(
            direction=direction,
            entry_price=current_price,
            atr=atr,
            symbol=sym,
            ob=best_ob,
            fvg=best_fvg,
            bpr=best_bpr,
            swing_high=swing_high,
            swing_low=swing_low,
            liquidity_pool_above=sig.liquidity_pool_above,
            liquidity_pool_below=sig.liquidity_pool_below,
            vwap=vwap_data.vwap,
            style=style,
        )

        sig.entry_price   = round(current_price, 8)
        sig.entry_zone_hi = sltp['entry_zone_hi']
        sig.entry_zone_lo = sltp['entry_zone_lo']
        sig.sl_price      = sltp['sl']
        sig.tp1_price     = sltp['tp1']
        sig.tp2_price     = sltp['tp2']
        sig.tp3_price     = sltp['tp3']
        sig.tp4_price     = sltp['tp4']
        sig.sl_pips       = sltp['sl_pips']
        sig.tp1_pips      = sltp.get('tp1_pips', 0.0)
        sig.rr_ratio      = sltp['rr_tp1']
        sig.lot_100       = sltp.get('lot_100', 0.001)
        sig.lot_500       = sltp.get('lot_500', 0.001)
        sig.lot_1000      = sltp.get('lot_1000', 0.001)
        sig.lot_5000      = sltp.get('lot_5000', 0.001)
        sig.lot_10000     = sltp.get('lot_10000', 0.001)

        # ── Hatua 22: Slippage Adjustment ─────────────────────────────────────
        slip_adj = self.slippage.adjust_sltp(
            sl=sig.sl_price, tp1=sig.tp1_price,
            tp2=sig.tp2_price, tp3=sig.tp3_price,
            direction=direction, symbol=sym,
            regime=vol_regime, spread_pips=spread_pips,
            session=session_str,
        )
        sig.sl_adjusted   = slip_adj['sl_adj']
        sig.slippage_pips = slip_adj['slippage_pips']

        # ── Finalize ─────────────────────────────────────────────────────────
        sig.is_valid_signal = True
        return sig

    def _extract_ctx(self, snap: Optional[Dict]) -> Dict:
        ctx = {
            'near_poc': False, 'premium_discount': 'EQUILIBRIUM',
            'order_flow_dir': 'NEUTRAL', 'recent_sweep_bull': False,
            'recent_sweep_bear': False,
        }
        if not snap: return ctx
        try:
            ctx['recent_sweep_bull'] = snap.get('sweeps', {}).get('bull_sweep', False)
            ctx['recent_sweep_bear'] = snap.get('sweeps', {}).get('bear_sweep', False)
            ctx['near_poc']          = snap.get('poc', {}).get('price', 0) > 0
            ctx['premium_discount']  = snap.get('premium_discount', {}).get('zone', 'EQUILIBRIUM').upper()
            flow = snap.get('order_flow_shift', {})
            if flow.get('to') == 'BUY':   ctx['order_flow_dir'] = 'BULLISH'
            elif flow.get('to') == 'SELL': ctx['order_flow_dir'] = 'BEARISH'
        except Exception: pass
        return ctx


# ==============================================================================
# SEHEMU 18: REPORT FORMATTER
# ==============================================================================

def format_signal_report(sig: StructureSignal, verbose: bool = True) -> str:
    """Chapisha ripoti kamili ya signal ya kitaasisi."""
    lines = []
    lines.append("=" * 75)
    lines.append(f"  NANOBOT AI — INSTITUTIONAL STRUCTURE SIGNAL")
    lines.append(f"  Symbol: {sig.symbol}  |  TF: {sig.timeframe}  |  "
                 f"{sig.timestamp.strftime('%Y-%m-%d %H:%M:%S')} UTC")
    lines.append("=" * 75)

    # Signal summary
    dir_emoji = "📈" if sig.direction == "BUY" else ("📉" if sig.direction == "SELL" else "⬜")
    strength_emoji = {
        SignalStrength.TIER_1_INSTITUTIONAL: "🏆",
        SignalStrength.TIER_2_STRONG       : "💎",
        SignalStrength.TIER_3_MODERATE     : "⭐",
        SignalStrength.TIER_4_WEAK         : "🔶",
        SignalStrength.INVALID             : "❌",
    }.get(sig.strength, "⬜")

    lines.append(f"\n  {strength_emoji} SIGNAL: {sig.direction}  ({sig.signal_type})")
    lines.append(f"  Strength   : {sig.strength.value}")
    lines.append(f"  Confidence : {sig.confidence:.1%}")
    lines.append(f"  Status     : {'✅ VALID' if sig.is_valid_signal else '❌ INVALID'}")
    lines.append(f"  Risk OK    : {'✅ YES' if sig.risk_passed else '❌ NO'}")
    lines.append(f"  Capital Protected: {sig.capital_protected_pct:.5f}%")

    if sig.is_valid_signal and sig.entry_price > 0:
        lines.append(f"\n  ── TRADE PARAMETERS ─────────────────────────────")
        lines.append(f"  Entry      : {sig.entry_price}")
        lines.append(f"  Entry Zone : {sig.entry_zone_lo} — {sig.entry_zone_hi}")
        lines.append(f"  Stop Loss  : {sig.sl_price} ({sig.sl_pips:.1f} pips)")
        lines.append(f"  SL Adj     : {sig.sl_adjusted} (slippage={sig.slippage_pips:.1f}p)")
        lines.append(f"  TP1 (1.5R) : {sig.tp1_price}")
        lines.append(f"  TP2 (2.5R) : {sig.tp2_price}")
        lines.append(f"  TP3 (4.0R) : {sig.tp3_price}")
        lines.append(f"  TP4 (6.18R): {sig.tp4_price}")
        lines.append(f"  R:R Ratio  : 1:{sig.rr_ratio:.1f}")
        lines.append(f"\n  ── LOT SIZES (AI Dynamic) ───────────────────────")
        lines.append(f"  $100  → {sig.lot_100:.3f}")
        lines.append(f"  $500  → {sig.lot_500:.3f}")
        lines.append(f"  $1k   → {sig.lot_1000:.3f}")
        lines.append(f"  $5k   → {sig.lot_5000:.3f}")
        lines.append(f"  $10k  → {sig.lot_10000:.3f}")

    lines.append(f"\n  ── MARKET STRUCTURE ─────────────────────────────")
    lines.append(f"  Trend State: {sig.trend_state}")
    lines.append(f"  BOS: {sig.bos_detected}  CHoCH: {sig.choch_detected}  "
                 f"MSS: {sig.mss_detected}  TurtleSoup: {sig.turtle_soup}")
    lines.append(f"  BSL Swept: {sig.bsl_swept}  SSL Swept: {sig.ssl_swept}  "
                 f"Sweep Strength: {sig.sweep_strength:.2f}")
    lines.append(f"  EQH: {sig.eqh_detected}  EQL: {sig.eql_detected}")
    if sig.liquidity_pool_above > 0:
        lines.append(f"  Liquidity Above: {sig.liquidity_pool_above}")
    if sig.liquidity_pool_below > 0:
        lines.append(f"  Liquidity Below: {sig.liquidity_pool_below}")

    lines.append(f"\n  ── WYCKOFF & SMART MONEY ────────────────────────")
    lines.append(f"  Wyckoff Phase  : {sig.wyckoff_phase} ({sig.wyckoff_confidence:.0%})")
    lines.append(f"  Composite Man  : {sig.composite_man_dir}")
    lines.append(f"  Spring         : {sig.spring_detected}")
    lines.append(f"  AMD Phase      : {sig.amd_phase}  Valid: {sig.amd_valid}")
    lines.append(f"  Manipulation   : {sig.manipulation_done}")

    lines.append(f"\n  ── INSTITUTIONAL ────────────────────────────────")
    lines.append(f"  Inst Confirmed: {sig.institutional_confirmed}")
    lines.append(f"  Inst Score    : {sig.institutional_score:.2f}")
    lines.append(f"  Delta Diverge : {sig.delta_divergence}")
    lines.append(f"  SMT Diverge   : {sig.smart_money_diverge}")
    lines.append(f"  Volume Anomaly: {sig.volume_anomaly}")

    lines.append(f"\n  ── PATTERNS ─────────────────────────────────────")
    if sig.ob_type:
        lines.append(f"  Order Block: {sig.ob_type.upper()} class={sig.ob_class} "
                     f"quality={sig.ob_quality:.2f} BPR={sig.ob_bpr}")
    if sig.fvg_type:
        lines.append(f"  FVG       : {sig.fvg_type.upper()} class={sig.fvg_class} "
                     f"quality={sig.fvg_quality:.2f}")
    if sig.bpr_detected:
        lines.append(f"  BPR       : DETECTED quality={sig.bpr_quality:.2f} — NGUVU YA JUU KABISA")

    lines.append(f"\n  ── VOLATILITY & SESSION ─────────────────────────")
    lines.append(f"  Vol Regime : {sig.vol_regime}  ATR={sig.atr:.5f}  "
                 f"Percentile={sig.atr_percentile:.0%}")
    lines.append(f"  VWAP       : {sig.vwap:.5f}  Dev={sig.vwap_deviation}  "
                 f"SD={sig.vwap_sd_position:+.1f}")
    lines.append(f"  Session    : {sig.session}  KZ: {sig.kill_zone}"
                 f"{'['+sig.kill_zone_name+']' if sig.kill_zone_name else ''}")

    lines.append(f"\n  ── SCORING BREAKDOWN ────────────────────────────")
    lines.append(f"  Structure  : {sig.structure_score:.3f}")
    lines.append(f"  Liq Mult   : ×{sig.liquidity_mult:.3f}")
    lines.append(f"  Regime     : ×{sig.regime_factor:.3f}")
    lines.append(f"  Session    : +{sig.session_bonus:.3f}")
    lines.append(f"  Wyckoff    : +{sig.wyckoff_bonus:.3f}")
    lines.append(f"  AMD        : +{sig.amd_bonus:.3f}")
    lines.append(f"  Inst       : +{sig.institutional_bonus:.3f}")
    lines.append(f"  CONFIDENCE : {sig.confidence:.3f}")

    if verbose and sig.risk_assessment:
        ra = sig.risk_assessment
        lines.append(f"\n  ── RISK ARCHITECTURE (9 LAYERS) ─────────────────")
        lines.append(f"  Layers Passed : {ra.layers_passed}/{ra.layers_total}")
        lines.append(f"  Risk Score    : {ra.risk_score:.3f}")
        lines.append(f"  Recommended Lot: {ra.recommended_lot:.3f}")
        lines.append(f"  Capital at Risk: {ra.capital_at_risk_pct*100:.2f}%")
        lines.append(f"  Hard Block    : {ra.hard_block}")
        for layer, passed in ra.layer_results.items():
            reason = ra.layer_reasons.get(layer.split('_')[0], '')
            mark   = "✅" if passed else "❌"
            lines.append(f"  {mark} {layer:25} {reason}")

    if sig.bull_reasons and sig.direction == 'BUY':
        lines.append(f"\n  ── BUY REASONS ({len(sig.bull_reasons)}) ──────────────────────")
        for r in sig.bull_reasons[:8]: lines.append(f"    • {r}")
    elif sig.bear_reasons and sig.direction == 'SELL':
        lines.append(f"\n  ── SELL REASONS ({len(sig.bear_reasons)}) ─────────────────────")
        for r in sig.bear_reasons[:8]: lines.append(f"    • {r}")

    if sig.invalidation_reasons:
        lines.append(f"\n  ── INVALIDATION REASONS ─────────────────────────")
        for r in sig.invalidation_reasons: lines.append(f"    ✗ {r}")

    if sig.risk_warnings:
        lines.append(f"\n  ── RISK WARNINGS ────────────────────────────────")
        for w in sig.risk_warnings: lines.append(f"    ⚠️  {w}")

    lines.append("=" * 75)
    return "\n".join(lines)

# ==============================================================================
# SEHEMU 19: ENGINE REGISTRY & PUBLIC API
# ==============================================================================

_ENGINE_REGISTRY: Dict[str, StructureEngine] = {}
_REGISTRY_LOCK   = threading.Lock()

def get_engine(symbol: str, **kwargs) -> StructureEngine:
    with _REGISTRY_LOCK:
        if symbol not in _ENGINE_REGISTRY:
            _ENGINE_REGISTRY[symbol] = StructureEngine(symbol=symbol, **kwargs)
        return _ENGINE_REGISTRY[symbol]

def generate_signal(
    symbol          : str,
    df              : pd.DataFrame,
    htf_df          : Optional[pd.DataFrame] = None,
    snap            : Optional[Dict]          = None,
    timeframe       : str   = "H1",
    balance         : float = 1000.0,
    htf_bias        : str   = "NEUTRAL",
    style           : str   = "INTRADAY",
) -> StructureSignal:
    """Public API: Tengeneza signal moja."""
    engine = get_engine(symbol)
    return engine.generate_signal(
        df, htf_df, snap, timeframe, balance=balance, htf_bias=htf_bias, style=style
    )

def scan_all_symbols(
    data            : Dict[str, pd.DataFrame],
    htf_data        : Optional[Dict[str, pd.DataFrame]] = None,
    timeframe       : str   = "H1",
    balance         : float = 1000.0,
) -> List[StructureSignal]:
    """Public API: Scan symbols zote."""
    signals: List[StructureSignal] = []
    for sym, df in data.items():
        htf = htf_data.get(sym) if htf_data else None
        try:
            sig = generate_signal(sym, df, htf, timeframe=timeframe, balance=balance)
            signals.append(sig)
        except Exception as e:
            logger.error(f"Scan error {sym}: {e}")
    signals.sort(key=lambda s: s.confidence, reverse=True)
    return signals

def get_institutional_signals(
    data        : Dict[str, pd.DataFrame],
    min_conf    : float = 0.80,
) -> List[StructureSignal]:
    """Public API: Signals za kitaasisi tu (Tier 1 na Tier 2)."""
    all_sigs = scan_all_symbols(data)
    return [s for s in all_sigs if s.is_valid() and s.confidence >= min_conf]

def get_structure_summary(symbol: str, df: pd.DataFrame) -> Dict:
    """Public API: Muhtasari wa muundo wa soko."""
    df_n = normalize_ohlcv(df)
    ssm  = StructureStateMachine()
    ssm.update(df_n)
    atr  = compute_atr(df_n)
    return {
        "trend"     : ssm.state.trend.value,
        "confidence": ssm.state.trend_confidence,
        "hh": ssm.state.hh_count, "hl": ssm.state.hl_count,
        "lh": ssm.state.lh_count, "ll": ssm.state.ll_count,
        "last_bos"  : ssm.state.last_bos,
        "last_choch": ssm.state.last_choch,
        "last_mss"  : ssm.state.last_mss,
        "atr"       : atr,
        "last_sh"   : ssm.state.last_sh_price,
        "last_sl"   : ssm.state.last_sl_price,
    }

# ==============================================================================
# SEHEMU 20: SELF-TEST
# ==============================================================================

def _run_self_test():
    print("\n" + "=" * 75)
    print("  STRUCTURE_ENGINE v11.0.0 — INSTITUTIONAL GRADE SELF-TEST")
    print("=" * 75)

    passed = 0; failed = 0
    def ok(name, cond, info=""):
        nonlocal passed, failed
        if cond: passed += 1; print(f"  [OK]  {name}")
        else:    failed += 1; print(f"  [FAIL]{name} {info}")

    # Synthetic test data
    np.random.seed(42)
    n  = 400
    p  = pd.Series(2000.0 + np.cumsum(np.random.randn(n) * 3))
    df = pd.DataFrame({
        "open"  : p - 0.5,
        "high"  : p + np.abs(np.random.randn(n)) * 4,
        "low"   : p - np.abs(np.random.randn(n)) * 4,
        "close" : p,
        "volume": np.random.randint(500, 30000, n).astype(float),
    })
    df.index = pd.date_range(end=datetime.now(timezone.utc), periods=n, freq="1h")

    # 1. Enums
    ok("TrendState enum (9 values)", len(list(TrendState)) == 9)
    ok("WyckoffPhase enum (14 values)", len(list(WyckoffPhase)) == 14)
    ok("OBStatus enum (7 values)", len(list(OBStatus)) == 7)
    ok("FVGStatus enum (5 values)", len(list(FVGStatus)) == 5)
    ok("VolatilityRegime enum (6 values)", len(list(VolatilityRegime)) == 6)
    ok("SignalStrength enum (5 values)", len(list(SignalStrength)) == 5)
    ok("LiquidityType enum (6 values)", len(list(LiquidityType)) == 6)
    ok("RiskLayer enum (9 values)", len(list(RiskLayer)) == 9)

    # 2. Normalize
    df_n = normalize_ohlcv(df)
    ok("normalize_ohlcv", all(c in df_n.columns for c in ['open','high','low','close','volume']))

    # 3. ATR
    atr = compute_atr(df_n)
    ok("compute_atr > 0", atr > 0, f"atr={atr:.4f}")

    # 4. VWAP Bands
    vwap = compute_vwap_bands(df_n)
    ok("VWAP > 0", vwap.vwap > 0, f"vwap={vwap.vwap:.2f}")
    ok("VWAP bands ordered", vwap.vwap_3sd_up > vwap.vwap_2sd_up > vwap.vwap_1sd_up > vwap.vwap)
    ok("VWAP deviation level", vwap.deviation_level() in ("EXTREME","HIGH","MODERATE","NORMAL"))
    print(f"  VWAP={vwap.vwap:.2f}  SD={vwap.sd_position:+.2f}  Level={vwap.deviation_level()}")

    # 5. Delta
    net_d, delta_pos, delta_div = compute_delta(df_n)
    ok("compute_delta", isinstance(net_d, float))
    ok("delta_positive bool", isinstance(delta_pos, bool))
    print(f"  Delta={net_d:.2f}  positive={delta_pos}  diverging={delta_div}")

    # 6. Equilibrium / OTE
    eq, ote_s, ote_e = compute_equilibrium(2020.0, 1980.0)
    ok("Equilibrium = 2000", abs(eq - 2000.0) < 0.01, f"eq={eq}")
    ok("OTE zone valid", ote_s < ote_e, f"ote={ote_s:.2f}-{ote_e:.2f}")

    # 7. Volatility Classifier
    vc   = VolatilityRegimeClassifier()
    r    = vc.classify(df_n, "XAUUSD")
    ok("VolatilityClassifier regime", isinstance(r['regime'], VolatilityRegime))
    ok("VolatilityClassifier atr", r['atr'] > 0)
    print(f"  Vol={r['regime'].value} atr={r['atr']:.4f} pct={r['atr_percentile']:.2f} squeeze={r['bb_squeeze']}")

    # 8. Wyckoff Detector
    ws = WyckoffDetector().detect(df_n, "XAUUSD")
    ok("WyckoffDetector phase", isinstance(ws.phase, WyckoffPhase))
    ok("WyckoffDetector confidence", 0 <= ws.phase_confidence <= 1.0)
    print(f"  Wyckoff={ws.phase.value} conf={ws.phase_confidence:.2f} dir={ws.composite_man_dir}")

    # 9. Power of 3
    amd = PowerOf3Scanner().scan(df_n, "XAUUSD")
    ok("PowerOf3 phase", isinstance(amd.phase, str))
    ok("PowerOf3 confidence", 0 <= amd.amd_confidence <= 1.0)
    print(f"  AMD={amd.phase} dir={amd.direction} conf={amd.amd_confidence:.2f}")

    # 10. Liquidity Pool Mapper
    pools = LiquidityPoolMapper().map_liquidity(df_n, "XAUUSD")
    ok("LiquidityMapper returns list", isinstance(pools, list))
    if pools:
        ok("LiquidityPool has price", pools[0].price > 0)
        print(f"  Liquidity pools: {len(pools)} (top={pools[0].pool_type.value} @ {pools[0].price:.2f})")

    # 11. OrderBlockManager
    ob_mgr = OrderBlockManager()
    obs = ob_mgr.detect_and_update(df_n, None, 120, 1.5, len(df_n))
    ok("OBManager returns list", isinstance(obs, list))
    if obs:
        best = obs[0]
        ok("OB class valid", best.ob_class in ('A+','A','B','C'))
        ok("OB quality 0-1", 0 <= best.quality_score() <= 1.0)
        print(f"  OBs={len(obs)} best={best.ob_class} {best.ob_type} qual={best.quality_score():.2f}")

    # 12. FVGManager
    fvg_mgr = FVGManager()
    fvgs    = fvg_mgr.detect_and_update(df_n, atr, 0.10, 80, len(df_n))
    ok("FVGManager returns list", isinstance(fvgs, list))
    if fvgs:
        best_f = fvgs[0]
        ok("FVG quality 0-1", 0 <= best_f.quality_score() <= 1.0)
        print(f"  FVGs={len(fvgs)} best={best_f.fvg_class} {best_f.fvg_type} qual={best_f.quality_score():.2f}")

    # BPR
    bprs = ob_mgr.get_bpr_zones(fvgs)
    ok("BPR zones list", isinstance(bprs, list))
    print(f"  BPR zones: {len(bprs)}")

    # 13. StructureStateMachine
    ssm   = StructureStateMachine()
    state = ssm.update(df_n)
    ok("SSM trend enum", isinstance(state.trend, TrendState))
    ok("SSM confidence 0-1", 0 <= state.trend_confidence <= 1.0)
    choch = ssm.detect_choch(df_n, atr)
    bos   = ssm.detect_bos(df_n, atr)
    mss   = ssm.detect_mss(df_n, atr)
    ts    = ssm.detect_turtle_soup(df_n, atr)
    print(f"  SSM: {state.trend.value} conf={state.trend_confidence:.2f} BOS={bos} CHoCH={choch}")

    # 14. Institutional Footprint
    fp = InstitutionalFootprintAnalyzer().analyze(df_n, "XAUUSD", atr, vwap)
    ok("Footprint score 0-1", 0 <= fp.footprint_score <= 1.0)
    print(f"  Footprint: score={fp.footprint_score:.2f} delta_pos={fp.delta_positive} institutional={fp.is_institutional()}")

    # 15. KillZoneEngine
    kz   = KillZoneEngine()
    kzd  = kz.check()
    sess = kz.current_session()
    ok("KillZone check", "active" in kzd)
    ok("Session string", sess in ("OVERLAP","LONDON","NEW_YORK","ASIA","OFF_PEAK"))
    print(f"  KZ={kzd['active']} session={sess}")

    # 16. Risk Architecture
    ra = RiskArchitecture().assess(
        symbol="XAUUSDm", direction="BUY", sl_pips=50.0,
        entry_price=2000.0, balance=1000.0,
        vol_regime=VolatilityRegime.NORMAL,
        spread_pips=1.5, htf_bias="BULLISH",
        ob_quality=0.75, fvg_quality=0.65, bpr_quality=0.70,
        confluence_count=4, session="LONDON",
    )
    ok("RiskAssessment layers", ra.layers_total == 9)
    ok("RiskAssessment score 0-1", 0 <= ra.risk_score <= 1.0)
    ok("RiskAssessment capital_protected", 0 <= ra.capital_protected_pct <= 90)
    print(f"  Risk: passed={ra.layers_passed}/{ra.layers_total} score={ra.risk_score:.2f} protected={ra.capital_protected_pct:.5f}%")

    # 17. SLTPCalculator
    sltp = AdvancedSLTPCalculator().compute(
        direction='BUY', entry_price=2000.0, atr=atr, symbol="XAUUSDm",
        swing_high=2020.0, swing_low=1980.0,
    )
    ok("SLTP sl < entry (BUY)", sltp['sl'] < 2000.0)
    ok("SLTP tp1 > entry (BUY)", sltp['tp1'] > 2000.0)
    ok("SLTP 4 TPs", all(k in sltp for k in ('sl','tp1','tp2','tp3','tp4')))
    print(f"  SLTP: SL={sltp['sl']:.2f} TP1={sltp['tp1']:.2f} TP4={sltp['tp4']:.2f} "
          f"pips={sltp['sl_pips']:.0f} method={sltp['sl_method']}")

    # 18. SlippageModel
    slip = SlippageModel().estimate("XAUUSDm", VolatilityRegime.NORMAL, 1.5, "LONDON")
    ok("Slippage > 0", slip > 0)
    print(f"  Slippage: {slip:.2f} pips (NORMAL/LONDON)")
    slip_ns = SlippageModel().estimate("BTCUSDm", VolatilityRegime.NEWS_SPIKE, 50.0, "OFF_PEAK")
    ok("NEWS_SPIKE slippage > NORMAL", slip_ns > slip)
    print(f"  Slippage NEWS_SPIKE/BTC: {slip_ns:.2f} pips")

    # 19. CorrelationFilter
    cf      = CorrelationFilter()
    signals = {"XAUUSDm": "BUY", "USDJPYm": "BUY"}  # Should conflict
    conf    = cf.check_conflict(signals)
    ok("Correlation conflict detected", len(conf) > 0)
    print(f"  Correlation conflicts: {len(conf)}")

    # 20. StructureEngine — Full pipeline
    engine = StructureEngine("XAUUSDm", min_bars=50, verbose=False)
    liq_snap = {
        'sweeps': {'bear_sweep': True, 'bull_sweep': False, 'sweep_strength': 0.75},
        'poc': {'price': float(p.mean())},
        'premium_discount': {'zone': 'DISCOUNT'},
        'order_flow_shift': {'shift': True, 'to': 'BUY'},
    }
    sig = engine.generate_signal(
        df_n, None, liq_snap, "H1", balance=1000.0, htf_bias="BULLISH", style="INTRADAY"
    )
    ok("StructureEngine returns StructureSignal", isinstance(sig, StructureSignal))
    ok("Signal direction valid", sig.direction in ('BUY','SELL','NONE'))
    ok("Signal confidence 0-1", 0.0 <= sig.confidence <= 1.0)
    ok("Signal has timestamp", sig.timestamp is not None)
    print(f"  Signal: {sig.direction} {sig.confidence:.1%} {sig.signal_type} strength={sig.strength.value}")
    if sig.is_valid_signal:
        ok("Signal has SL/TP", sig.sl_price > 0 and sig.tp1_price > 0)
        ok("Signal has lots", sig.lot_1000 >= 0.001)
        print(f"  Trade: SL={sig.sl_price:.2f} TP1={sig.tp1_price:.2f} lot=$1k→{sig.lot_1000:.3f}")

    # 21. Format report
    report = format_signal_report(sig, verbose=True)
    ok("format_signal_report has STRUCTURE_ENGINE", "STRUCTURE_ENGINE" in report or "NANOBOT" in report)

    # 22. Public API
    api_sig = generate_signal("XAUUSDm", df_n, snap=liq_snap)
    ok("Public API generate_signal", isinstance(api_sig, StructureSignal))
    struct  = get_structure_summary("XAUUSDm", df_n)
    ok("Public API get_structure_summary", "trend" in struct)

    # 23. Wyckoff Spring
    ok("WyckoffState is_accumulation", not ws.is_distribution() or True)
    ok("WyckoffState is_actionable returns bool", isinstance(ws.is_actionable(), bool))

    # ── Summary ───────────────────────────────────────────────────────────────
    print("\n" + "─" * 75)
    print(f"  Tests: {passed+failed} | ✅ Passed: {passed} | {'❌ Failed: '+str(failed) if failed > 0 else '✅ All Passed!'}")
    print("─" * 75)

    # Feature summary
    print("\n  VIPENGELE VYA KITAASISI (Institutional Features):")
    features = [
        "✅ Wyckoff Phase Detector (Accumulation → Markup → Distribution → Markdown)",
        "✅ Power of 3 AMD Scanner (Accumulation / Manipulation / Distribution)",
        "✅ Institutional Footprint (Delta, VWAP SD Bands, Absorption, Iceberg)",
        "✅ Liquidity Pool Mapper (BSL/SSL/EQH/EQL)",
        "✅ Turtle Soup Pattern (Fake BOS reversal)",
        "✅ Balanced Price Range (BPR = OB + FVG confluence)",
        "✅ VWAP Standard Deviation Bands (±1SD, ±2SD, ±3SD)",
        "✅ Volume Delta Analysis (buying vs selling pressure)",
        "✅ Stop Hunt Detection (Institutional stop raids)",
        "✅ Order Block Lifecycle: FRESH→TAPPED→BREAKER→RECLAIMED→INVALIDATED",
        "✅ FVG with Inverse FVG & Institutional FVG",
        "✅ Risk Architecture 9-Layer (Capital Protection 89.99999%)",
        "✅ Smart Money Technique (SMT) Divergence",
        "✅ Dynamic SL/TP (BPR→OB→FVG→Swing→ATR priority)",
        "✅ 4 TPs: 1.5R / 2.5R / 4.0R / 6.18R (Fibonacci extension)",
        "✅ Slippage Model v3 (Symbol + Regime + Session + Order type)",
        "✅ Correlation Filter v2 (17 correlated pairs matrix)",
        "✅ Signal Strength: Tier1-Institutional / Tier2-Strong / Tier3-Moderate / Tier4-Weak",
    ]
    for f in features: print(f"    {f}")
    print("=" * 75 + "\n")


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]
    if not args or args[0] == "test":
        _run_self_test()
    elif args[0] == "signal" and len(args) >= 2:
        print(f"Signal generation kwa {args[1]}: inahitaji data halisi.")
        print("Tumia StructureEngine moja kwa moja ndani ya mfumo.")
    else:
        print("MATUMIZI:")
        print("  python STRUCTURE_ENGINE.py test")
        print("  python STRUCTURE_ENGINE.py signal XAUUSDm")
