#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
NEWS_ENGINE.PY — NANOBOT AI NEWS INTELLIGENCE ENGINE v1.0
================================================================================
Toleo   : 1.0.0
Tarehe  : 2026

MAELEZO:
    News Engine ni "macho ya nje" ya NanoBot AI — inasoma habari za soko
    kutoka FXStreet kisha inazigeuza kuwa intelligence inayounganika moja
    kwa moja na ADAPTIVE_LEARNING_V2 na mfumo wote wa NanoBot.

    Kanuni kuu moja (MUHIMU SANA):
    ─────────────────────────────
    "Habari sio msingi wa signals. Kama habari haieleweki vizuri,
     mfumo unaendelea na uchambuzi wa kawaida wa price + structure."

    Hii inamaanisha News Engine HAIZUII mfumo — inasaidia tu.

MUUNDO WA ENGINE (Layers 5):
    ┌─────────────────────────────────────────────────────────────┐
    │  LAYER 1: SessionClock  — Saa gani? Session ipi?           │
    │  LAYER 2: NewsFetcher   — Soma habari kutoka FXStreet RSS  │
    │  LAYER 3: NewsParser    — Elewa maana ya habari            │
    │  LAYER 4: MarketBias    — Geuza habari → bias ya soko      │
    │  LAYER 5: NewsAdaptor   — Unganika na AdaptiveLearning     │
    └─────────────────────────────────────────────────────────────┘

MUUNGANIKO NA NANOBOT:
    ✅ ADAPTIVE_LEARNING_V2 — NEWS_TIME mistake, boost/malus
    ✅ TRADE_EXECUTOR       — news_context katika kila cycle
    ✅ STRUCTURE_ENGINE     — confidence modifier ya signals
    ✅ Telegram             — arifa za news muhimu

WAKATI WA NEWS (UTC — Dar es Salaam = UTC+3):
    03:00–09:59  → ASIA     — news chache, volatility ndogo
    10:00–12:59  → PRE_LONDON — news zinaanza kuja
    13:00–15:59  → LONDON   — news nyingi, manipulation kubwa
    16:00–19:59  → NY_LONDON_OVL — news nyingi SANA, volatility kubwa
    20:00–22:59  → NEW_YORK  — news za Fed, US data
    23:00–02:59  → OFF      — news chache sana, mfumo unapuuza
================================================================================
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from collections import deque
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

# ── Optional imports ──────────────────────────────────────────────────────────
try:
    import feedparser
    _FEEDPARSER = True
except ImportError:
    _FEEDPARSER = False

try:
    import requests
    _REQUESTS = True
except ImportError:
    _REQUESTS = False

# ── NanoBot imports ───────────────────────────────────────────────────────────
try:
    from ADAPTIVE_LEARNING_V2 import AdaptiveLearningEngineV2, MistakeType
    _ADAPTIVE = True
except ImportError:
    _ADAPTIVE = False

try:
    import CONFIG as cfg
    _CFG = True
except ImportError:
    _CFG = False

# =============================================================================
# LOGGER
# =============================================================================

logger = logging.getLogger("NanoBot_NewsEngine")
if not logger.handlers:
    _fmt = logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
        "%Y-%m-%d %H:%M:%S"
    )
    _sh = logging.StreamHandler()
    _sh.setFormatter(_fmt)
    logger.addHandler(_sh)
    try:
        _fh = logging.FileHandler("news_engine.log", encoding="utf-8")
        _fh.setFormatter(_fmt)
        logger.addHandler(_fh)
    except Exception:
        pass
logger.setLevel(logging.INFO)


# =============================================================================
# LAYER 1: SESSION CLOCK — Wakati na Session
# =============================================================================

class TradingSession(Enum):
    ASIA         = "ASIA"          # 03:00–09:59 UTC
    PRE_LONDON   = "PRE_LONDON"    # 10:00–12:59 UTC
    LONDON       = "LONDON"        # 13:00–15:59 UTC
    NY_OVL       = "NY_OVL"        # 16:00–19:59 UTC (overlap — nguvu zaidi)
    NEW_YORK     = "NEW_YORK"      # 20:00–22:59 UTC
    OFF          = "OFF"           # 23:00–02:59 UTC


@dataclass
class SessionProfile:
    """Tabia ya kila session — AI inatumia hii kujua ni lini isikilize news."""
    session        : TradingSession
    news_level     : str    # VERY_HIGH | HIGH | MEDIUM | LOW | VERY_LOW
    news_weight    : float  # 0.0 → 1.0 — uzito wa news katika uchambuzi
    volatility     : str    # VERY_HIGH | HIGH | MEDIUM | LOW
    trust_news     : bool   # Je, tuamini news katika session hii?
    description    : str    # Maelezo mfupi


# Mfano wa session profiles — kujua tabia ya kila kipindi
SESSION_PROFILES: Dict[TradingSession, SessionProfile] = {

    TradingSession.ASIA: SessionProfile(
        session     = TradingSession.ASIA,
        news_level  = "LOW",
        news_weight = 0.25,   # News za Asia zina uzito mdogo kwa Forex/Gold
        volatility  = "LOW",
        trust_news  = False,  # Asia mara nyingi ni consolidation — pumzika
        description = "Asia: soko linajipanga, habari chache, subiri London"
    ),

    TradingSession.PRE_LONDON: SessionProfile(
        session     = TradingSession.PRE_LONDON,
        news_level  = "MEDIUM",
        news_weight = 0.45,   # News zinaanza kuja kutoka Europe
        volatility  = "MEDIUM",
        trust_news  = True,
        description = "Pre-London: habari za Europe zinaanza, angalia USD/EUR"
    ),

    TradingSession.LONDON: SessionProfile(
        session     = TradingSession.LONDON,
        news_level  = "HIGH",
        news_weight = 0.70,   # London ni wakati wa manipulation + news
        volatility  = "HIGH",
        trust_news  = True,
        description = "London: habari nyingi, manipulation kubwa, angalia kwa makini"
    ),

    TradingSession.NY_OVL: SessionProfile(
        session     = TradingSession.NY_OVL,
        news_level  = "VERY_HIGH",
        news_weight = 0.90,   # Overlap — wakati wa nguvu zaidi duniani
        volatility  = "VERY_HIGH",
        trust_news  = True,
        description = "NY+London Overlap: wakati mkali zaidi — habari + movement kubwa"
    ),

    TradingSession.NEW_YORK: SessionProfile(
        session     = TradingSession.NEW_YORK,
        news_level  = "HIGH",
        news_weight = 0.75,   # Fed, US data, NFP — muhimu sana
        volatility  = "HIGH",
        trust_news  = True,
        description = "New York: Fed news, US data, continuation au reversal"
    ),

    TradingSession.OFF: SessionProfile(
        session     = TradingSession.OFF,
        news_level  = "VERY_LOW",
        news_weight = 0.05,   # Karibu sifuri — mfumo unapuuza news
        volatility  = "LOW",
        trust_news  = False,  # OFF session: tegemea price action tu
        description = "Off session: soko lingelala, pumzika, usifanye trades mpya"
    ),
}


class SessionClock:
    """
    Saa ya mfumo — inajua ni wakati gani wa soko.

    Inazingatia UTC safi kwa sababu brokers zote (Exness, Deriv)
    zinatumia UTC kwenye server zao.
    """

    @staticmethod
    def utc_now() -> datetime:
        return datetime.now(timezone.utc).replace(tzinfo=None)

    @staticmethod
    def get_session(dt: Optional[datetime] = None) -> TradingSession:
        """Pata session ya sasa kulingana na saa ya UTC."""
        if dt is None:
            dt = SessionClock.utc_now()
        h = dt.hour

        if 3  <= h < 10: return TradingSession.ASIA
        if 10 <= h < 13: return TradingSession.PRE_LONDON
        if 13 <= h < 16: return TradingSession.LONDON
        if 16 <= h < 20: return TradingSession.NY_OVL
        if 20 <= h < 23: return TradingSession.NEW_YORK
        return TradingSession.OFF  # 23:00–02:59

    @staticmethod
    def get_profile(dt: Optional[datetime] = None) -> SessionProfile:
        """Pata profile kamili ya session ya sasa."""
        sess = SessionClock.get_session(dt)
        return SESSION_PROFILES[sess]

    @staticmethod
    def minutes_to_next_session(dt: Optional[datetime] = None) -> int:
        """Dakika ngapi mpaka session inayofuata ianze."""
        if dt is None:
            dt = SessionClock.utc_now()
        h, m = dt.hour, dt.minute

        # Mabadiliko ya session (UTC)
        boundaries = [3, 10, 13, 16, 20, 23]
        current_mins = h * 60 + m

        for b in boundaries:
            b_mins = b * 60
            if b_mins > current_mins:
                return b_mins - current_mins

        # Kama tayari tumepita 23:00, next ni 03:00 siku inayofuata
        return (24 * 60 + 3 * 60) - current_mins


# =============================================================================
# LAYER 2: SYMBOL INTELLIGENCE — Mfumo wa kujua symbols na uhusiano wao
# =============================================================================

# Ramani kamili ya symbols — AI inatumia hii kujua nani ni nani kwenye news
SYMBOL_INTELLIGENCE: Dict[str, Dict[str, Any]] = {

    # ── Major Currencies ──────────────────────────────────────────────────────
    "USD": {
        "type"      : "currency",
        "behavior"  : "safe_haven",
        "aliases"   : ["usd", "us dollar", "dollar", "greenback", "buck",
                        "dxy", "dollar index", "federal reserve", "fed",
                        "fomc", "jerome powell", "us economy"],
        "affects"   : ["EURUSD", "GBPUSD", "AUDUSD", "NZDUSD", "XAUUSD",
                        "BTCUSD", "USDJPY", "USDCAD", "USDCHF",
                        # Exness symbols
                        "EURUSDm", "GBPUSDm", "AUDUSDm", "NZDUSDm",
                        "XAUUSDm", "BTCUSDm", "USDJPYm", "USDCADm",
                        # Deriv symbols
                        "EURUSD", "GBPUSD", "AUDUSD", "XAUUSD"],
        "inverse"   : True,   # USD strong → EURUSD chini (inverse relationship)
        "weight"    : 1.0,    # Muhimu zaidi duniani
    },

    "EUR": {
        "type"      : "currency",
        "behavior"  : "major",
        "aliases"   : ["eur", "euro", "eurozone", "ecb", "european central bank",
                        "lagarde", "eu economy", "inflation europe"],
        "affects"   : ["EURUSD", "EURGBP", "EURJPY", "EURUSDm"],
        "inverse"   : False,
        "weight"    : 0.85,
    },

    "GBP": {
        "type"      : "currency",
        "behavior"  : "major",
        "aliases"   : ["gbp", "pound", "sterling", "cable", "boe",
                        "bank of england", "uk economy", "britain",
                        "united kingdom", "brexit"],
        "affects"   : ["GBPUSD", "GBPJPY", "EURGBP", "GBPUSDm"],
        "inverse"   : False,
        "weight"    : 0.80,
    },

    "JPY": {
        "type"      : "currency",
        "behavior"  : "safe_haven",
        "aliases"   : ["jpy", "yen", "boj", "bank of japan", "japan",
                        "japanese economy", "kuroda", "ueda"],
        "affects"   : ["USDJPY", "EURJPY", "GBPJPY", "USDJPYm"],
        "inverse"   : True,   # JPY strong → USDJPY chini
        "weight"    : 0.75,
    },

    "AUD": {
        "type"      : "currency",
        "behavior"  : "risk_asset",
        "aliases"   : ["aud", "aussie", "australian dollar", "rba",
                        "reserve bank australia", "australia",
                        "china trade"],  # AUD inaathiriwa na China
        "affects"   : ["AUDUSD", "AUDJPY"],
        "inverse"   : False,
        "weight"    : 0.65,
    },

    "NZD": {
        "type"      : "currency",
        "behavior"  : "risk_asset",
        "aliases"   : ["nzd", "kiwi", "new zealand dollar", "rbnz",
                        "reserve bank new zealand", "new zealand"],
        "affects"   : ["NZDUSD", "NZDJPY"],
        "inverse"   : False,
        "weight"    : 0.60,
    },

    "CAD": {
        "type"      : "currency",
        "behavior"  : "commodity_linked",
        "aliases"   : ["cad", "loonie", "canadian dollar", "boc",
                        "bank of canada", "canada", "oil prices"],
        "affects"   : ["USDCAD"],
        "inverse"   : True,   # CAD strong → USDCAD chini
        "weight"    : 0.65,
    },

    "CHF": {
        "type"      : "currency",
        "behavior"  : "safe_haven",
        "aliases"   : ["chf", "franc", "swiss franc", "snb",
                        "swiss national bank", "switzerland"],
        "affects"   : ["USDCHF", "EURCHF"],
        "inverse"   : True,
        "weight"    : 0.60,
    },

    # ── Commodities ───────────────────────────────────────────────────────────
    "GOLD": {
        "type"      : "commodity",
        "behavior"  : "safe_haven",
        "aliases"   : ["gold", "xauusd", "xau", "precious metals",
                        "bullion", "yellow metal", "gold prices"],
        "affects"   : ["XAUUSD", "XAUUSDm"],
        "inverse"   : False,
        "weight"    : 0.90,
        "safe_haven": True,   # Inapanda wakati wa hofu
    },

    "OIL": {
        "type"      : "commodity",
        "behavior"  : "risk_asset",
        "aliases"   : ["oil", "crude", "wti", "brent", "opec",
                        "petroleum", "energy prices"],
        "affects"   : ["USOIL", "USOil"],
        "inverse"   : False,
        "weight"    : 0.70,
    },

    "SILVER": {
        "type"      : "commodity",
        "behavior"  : "safe_haven",
        "aliases"   : ["silver", "xagusd", "xag"],
        "affects"   : ["XAGUSD"],
        "inverse"   : False,
        "weight"    : 0.55,
    },

    # ── Crypto ────────────────────────────────────────────────────────────────
    "BTC": {
        "type"      : "crypto",
        "behavior"  : "risk_asset",
        "aliases"   : ["btc", "bitcoin", "crypto", "digital asset",
                        "cryptocurrency", "btcusd"],
        "affects"   : ["BTCUSD", "BTCUSDm"],
        "inverse"   : False,
        "weight"    : 0.70,
    },

    "ETH": {
        "type"      : "crypto",
        "behavior"  : "risk_asset",
        "aliases"   : ["eth", "ethereum", "ether"],
        "affects"   : ["ETHUSD"],
        "inverse"   : False,
        "weight"    : 0.55,
    },

    # ── Indices ───────────────────────────────────────────────────────────────
    "NASDAQ": {
        "type"      : "index",
        "behavior"  : "risk_asset",
        "aliases"   : ["nasdaq", "nas100", "tech stocks", "technology",
                        "apple", "microsoft", "meta", "google", "amazon"],
        "affects"   : ["USTECH", "USTECHm", "NAS100"],
        "inverse"   : False,
        "weight"    : 0.75,
    },

    "DOW": {
        "type"      : "index",
        "behavior"  : "risk_asset",
        "aliases"   : ["dow jones", "us30", "dow", "djia",
                        "wall street", "us stocks"],
        "affects"   : ["US30", "US30m"],
        "inverse"   : False,
        "weight"    : 0.70,
    },

    # ── Macro Themes — si symbol moja bali hali ya soko ──────────────────────
    "RISK_OFF": {
        "type"      : "macro",
        "behavior"  : "sentiment",
        "aliases"   : ["risk off", "risk aversion", "safe haven demand",
                        "geopolitical", "war", "conflict", "crisis",
                        "recession fears", "banking crisis", "fear"],
        "affects"   : [],   # Handled separately
        "inverse"   : False,
        "weight"    : 0.95,
        "is_macro"  : True,
    },

    "RISK_ON": {
        "type"      : "macro",
        "behavior"  : "sentiment",
        "aliases"   : ["risk on", "risk appetite", "optimism",
                        "growth", "recovery", "positive sentiment",
                        "bull market"],
        "affects"   : [],
        "inverse"   : False,
        "weight"    : 0.90,
        "is_macro"  : True,
    },

    "INFLATION": {
        "type"      : "macro",
        "behavior"  : "driver",
        "aliases"   : ["inflation", "cpi", "pce", "price pressure",
                        "cost of living", "consumer prices", "core inflation"],
        "affects"   : [],
        "inverse"   : False,
        "weight"    : 0.90,
        "is_macro"  : True,
    },

    "INTEREST_RATE": {
        "type"      : "macro",
        "behavior"  : "driver",
        "aliases"   : ["interest rate", "rate hike", "rate cut",
                        "monetary policy", "hawkish", "dovish",
                        "rate decision", "basis points", "bps"],
        "affects"   : [],
        "inverse"   : False,
        "weight"    : 0.95,
        "is_macro"  : True,
    },
}

# Maneno yanayoonyesha nguvu (bullish) na udhaifu (bearish)
SENTIMENT_WORDS = {
    "bullish": [
        "gain", "gains", "rise", "rises", "rises", "strong", "strength",
        "surge", "surges", "rally", "rallies", "support", "supported",
        "higher", "upside", "bullish", "positive", "robust", "solid",
        "recover", "recovery", "rebound", "boost", "boosted", "firm",
        "firms", "buy", "buying", "demand", "hawkish", "hike", "hikes",
        "increase", "increased", "uptick", "optimism", "confident",
        "upward", "outperform", "beat", "beats", "exceed", "exceeds",
    ],
    "bearish": [
        "fall", "falls", "drop", "drops", "weak", "weakness", "decline",
        "declines", "slip", "slips", "slump", "slumps", "lower", "downside",
        "bearish", "negative", "concern", "concerns", "pressure", "pressured",
        "sell", "selling", "supply", "dovish", "cut", "cuts", "decrease",
        "downtick", "pessimism", "uncertain", "uncertainty", "risk",
        "below", "underperform", "miss", "misses", "disappoint",
        "disappoint", "crisis", "crash", "collapse", "fears",
    ],
    "neutral": [
        "stable", "steady", "unchanged", "flat", "mixed", "sideways",
        "consolidate", "range", "wait", "hold", "pause", "caution",
    ],
}

# Maneno ya high-impact news (huathiri soko zaidi)
HIGH_IMPACT_KEYWORDS = [
    "nfp", "non-farm", "payroll", "fomc", "fed decision", "rate decision",
    "cpi report", "gdp", "inflation data", "unemployment", "jobs report",
    "interest rate", "central bank", "emergency", "crisis", "war",
    "geopolitical", "surprise", "shock", "unexpected",
]


# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass
class ParsedNews:
    """Habari moja baada ya kuchambuliwa na AI."""
    # Taarifa za asili
    title          : str   = ""
    summary        : str   = ""
    url            : str   = ""
    published_at   : str   = ""
    source         : str   = "FXStreet"

    # Matokeo ya uchambuzi
    detected_assets: List[str] = field(default_factory=list)  # ["USD", "GOLD"]
    sentiment      : str   = "NEUTRAL"    # BULLISH | BEARISH | NEUTRAL
    sentiment_score: float = 0.0          # -1.0 → +1.0
    confidence     : float = 0.0          # 0.0 → 1.0 — tunaamini kiasi gani

    # Trading implications
    affected_pairs : List[str] = field(default_factory=list)
    direction_map  : Dict[str, str] = field(default_factory=dict)  # {"EURUSD": "SELL"}

    # Uzito na umuhimu
    impact_level   : str   = "LOW"        # HIGH | MEDIUM | LOW
    is_high_impact : bool  = False
    is_macro       : bool  = False

    # Muda
    fetched_at     : float = field(default_factory=time.time)
    session        : str   = ""

    # Hali ya uchambuzi
    parse_success  : bool  = False
    parse_reason   : str   = ""

    def is_fresh(self, max_age_minutes: int = 60) -> bool:
        """Je, habari hii bado ni mpya?"""
        age = (time.time() - self.fetched_at) / 60
        return age <= max_age_minutes

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SessionBias:
    """Bias ya jumla ya session mzima kulingana na news zote."""
    session        : str   = ""
    dominant_asset : str   = ""     # Asset inayoongoza habari
    overall_bias   : str   = "NEUTRAL"   # BULLISH_USD | BEARISH_EUR | RISK_OFF | n.k
    bias_score     : float = 0.0    # Nguvu ya bias (-1.0 → +1.0)
    confidence     : float = 0.0    # Tunaamini kiasi gani
    news_count     : int   = 0      # News ngapi zilisomwa
    clear_enough   : bool  = False  # Je, bias iko wazi vya kutosha kufanya maamuzi?
    trading_hint   : str   = ""     # Maelekezo kwa mfumo
    computed_at    : float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class NewsAssessment:
    """
    Tathmini kamili ya news kwa ajili ya ADAPTIVE_LEARNING na TRADE_EXECUTOR.

    Hii ndiyo "jibu" la News Engine linalotumiwa na mfumo wote.
    """
    # Hali ya session
    session              : str   = ""
    session_trusts_news  : bool  = False    # Je, session hii inaamini news?
    news_weight          : float = 0.0      # Uzito wa news katika maamuzi

    # Bias ya soko
    session_bias         : Optional[SessionBias] = None

    # Marekebisho ya confidence
    confidence_modifier  : float = 0.0    # -0.20 → +0.20 — ongeza/punguza confidence
    boost_direction      : str   = ""     # "BUY" | "SELL" | "" — upande unaosaidiwa na news

    # Habari muhimu
    high_impact_detected : bool  = False
    high_impact_news     : List[str] = field(default_factory=list)

    # Tahadhari
    warnings             : List[str] = field(default_factory=list)
    should_pause_trading : bool  = False   # True kama news ni hatari sana

    # Kwa AdaptiveLearning — mistake type
    news_mistake_risk    : str   = ""     # MistakeType.NEWS_TIME kama hatari

    # Raw data
    news_count           : int   = 0
    parsed_news          : List[ParsedNews] = field(default_factory=list)

    # Metadata
    assessed_at          : float = field(default_factory=time.time)
    fallback_mode        : bool  = False   # True = news haieleweki, tumia price action

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        if self.session_bias:
            d['session_bias'] = self.session_bias.to_dict()
        return d

    def get_confidence_for_signal(
        self,
        signal_direction: str,
        symbol: str,
        base_confidence: float
    ) -> float:
        """
        Hesabu confidence ya mwisho ukichanganya na news.

        Kanuni: news inasaidia tu — haizuii.
        Kama news haieleweki → confidence inabaki ile ile.
        """
        if self.fallback_mode or not self.session_trusts_news:
            return base_confidence   # Rudi confidence ya asili — news haieleweki

        mod = 0.0

        # Kama news inasema upande ule ule na signal → ongeza kidogo
        if self.boost_direction and self.boost_direction == signal_direction:
            mod += self.confidence_modifier * 0.5   # Nusu ya modifier tu

        # Kama news inasema kinyume na signal → punguza kidogo
        elif self.boost_direction and self.boost_direction != signal_direction:
            mod -= self.confidence_modifier * 0.3

        # Kama high impact news ipo na haijaeleweka vizuri → punguza kidogo
        if self.high_impact_detected and not self.boost_direction:
            mod -= 0.05

        final = base_confidence + mod
        return float(max(0.30, min(0.99, final)))


# =============================================================================
# LAYER 2: NEWS FETCHER — Soma habari kutoka FXStreet
# =============================================================================

# RSS feeds za FXStreet (zote zinafanya kazi bila API key)
FXSTREET_FEEDS = [
    "https://www.fxstreet.com/rss/news",
    "https://www.fxstreet.com/rss/analysis",
    "https://www.fxstreet.com/rss/news/forex",
]

# Kwa forex factory economic calendar (optional)
FOREX_FACTORY_FEED = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"


class NewsFetcher:
    """
    Inasoma habari kutoka FXStreet RSS bila API key.

    Inaweka cache ya dakika 15 ili isipigie simu mara kwa mara.
    """

    CACHE_MINUTES = 15       # Cache habari kwa dakika 15
    MAX_NEWS_AGE_HOURS = 6   # Habari za zaidi ya masaa 6 zisipuuziwe

    def __init__(self):
        self._cache: List[Dict[str, str]] = []
        self._cache_time: float = 0.0
        self._lock = threading.Lock()
        self._fetch_errors: int = 0

    def fetch(self, force: bool = False) -> List[Dict[str, str]]:
        """
        Soma habari mpya kutoka FXStreet.

        Returns:
            Orodha ya dicts zenye: title, summary, url, published
        """
        with self._lock:
            # Angalia cache kwanza
            cache_age = (time.time() - self._cache_time) / 60
            if not force and self._cache and cache_age < self.CACHE_MINUTES:
                logger.debug("NewsCache: kutumia cache (%.1f dak)", cache_age)
                return self._cache

            # Soma kutoka FXStreet
            articles: List[Dict[str, str]] = []

            if not _FEEDPARSER and not _REQUESTS:
                logger.warning("feedparser na requests hazipo — hakuna news")
                return self._fallback_articles()

            for feed_url in FXSTREET_FEEDS:
                try:
                    batch = self._fetch_feed(feed_url)
                    articles.extend(batch)
                    if batch:
                        logger.info("NewsFetcher: %d habari kutoka %s",
                                    len(batch), feed_url.split("/")[-1])
                except Exception as e:
                    logger.debug("NewsFetcher error (%s): %s", feed_url, e)
                    self._fetch_errors += 1

            # Ondoa duplicates kwa URL
            seen_urls = set()
            unique = []
            for a in articles:
                url = a.get("url", "")
                if url not in seen_urls:
                    seen_urls.add(url)
                    unique.append(a)

            if unique:
                self._cache = unique
                self._cache_time = time.time()
                self._fetch_errors = 0
                logger.info("NewsFetcher: %d habari za kipekee zimepatikana", len(unique))
            else:
                logger.warning("NewsFetcher: hakuna habari — kutumia cache au fallback")
                if not self._cache:
                    return self._fallback_articles()

            return self._cache

    def _fetch_feed(self, url: str) -> List[Dict[str, str]]:
        """Soma RSS feed moja."""
        articles = []

        if _FEEDPARSER:
            feed = feedparser.parse(url)
            for entry in feed.entries[:20]:   # Max 20 kwa feed
                title   = getattr(entry, "title",   "")
                summary = getattr(entry, "summary", "") or getattr(entry, "description", "")
                link    = getattr(entry, "link",    "")
                pub     = getattr(entry, "published","") or str(getattr(entry, "updated", ""))
                if title:
                    articles.append({
                        "title"    : title,
                        "summary"  : summary[:500],   # Max 500 chars
                        "url"      : link,
                        "published": pub,
                    })

        elif _REQUESTS:
            # Fallback: kutumia requests na basic XML parsing
            r = requests.get(url, timeout=10,
                             headers={"User-Agent": "NanoBot-AI/14.0"})
            r.raise_for_status()
            # Basic title extraction
            titles = re.findall(r"<title><!\[CDATA\[(.+?)\]\]></title>", r.text)
            for t in titles[:15]:
                if len(t) > 20:   # Ondoa titles fupi sana
                    articles.append({
                        "title"    : t,
                        "summary"  : "",
                        "url"      : "",
                        "published": "",
                    })

        return articles

    @staticmethod
    def _fallback_articles() -> List[Dict[str, str]]:
        """
        Kama hakuna internet au feedparser — rudisha orodha tupu.
        Mfumo utaendelea na price action tu (fallback mode).
        """
        logger.info("NewsFetcher: Fallback mode — mfumo utatumia price action tu")
        return []


# =============================================================================
# LAYER 3: NEWS PARSER — Elewa maana ya habari
# =============================================================================

class NewsParser:
    """
    Inachambua kila habari na kutoa maana yake kwa lugha ya trading.

    Hii si AI ya kubwa — ni mfumo wa akili iliyopangwa vizuri
    unaotumia maneno na uhusiano wa symbols.
    """

    MIN_CONFIDENCE = 0.35   # Chini ya hii → tunapuuza habari hii

    def __init__(self):
        # Tengeneza lookup ya haraka kwa aliases
        self._alias_lookup: Dict[str, str] = {}
        for asset, data in SYMBOL_INTELLIGENCE.items():
            for alias in data.get("aliases", []):
                self._alias_lookup[alias.lower()] = asset

    def parse(self, article: Dict[str, str]) -> ParsedNews:
        """
        Chambua habari moja na toa ParsedNews.

        Hatua:
        1. Safisha text
        2. Tambua assets (USD, Gold, n.k)
        3. Pima sentiment (bullish/bearish)
        4. Hesabu confidence
        5. Geuza → pairs na direction
        """
        news = ParsedNews(
            title      = article.get("title",   ""),
            summary    = article.get("summary", ""),
            url        = article.get("url",     ""),
            published_at = article.get("published", ""),
            session    = SessionClock.get_session().value,
            fetched_at = time.time(),
        )

        # Text inayochambuliwa (title ni muhimu zaidi)
        full_text = f"{news.title} {news.summary}".lower().strip()

        if len(full_text) < 10:
            news.parse_reason = "Text fupi sana"
            return news

        # 1. Tambua assets
        news.detected_assets = self._detect_assets(full_text)

        if not news.detected_assets:
            news.parse_reason = "Hakuna asset inayojulikana"
            # Angalia macro themes hata kama asset haijulikani
            macro = self._detect_macro(full_text)
            if macro:
                news.detected_assets = [macro]
                news.is_macro = True

        # 2. Pima sentiment
        news.sentiment, news.sentiment_score = self._measure_sentiment(full_text)

        # 3. Angalia high impact
        news.is_high_impact = self._is_high_impact(full_text)
        news.impact_level   = "HIGH" if news.is_high_impact else (
                               "MEDIUM" if abs(news.sentiment_score) > 0.3 else "LOW")

        # 4. Hesabu confidence
        news.confidence = self._compute_confidence(news)

        if news.confidence < self.MIN_CONFIDENCE:
            news.parse_reason = f"Confidence chini sana ({news.confidence:.2f})"
            return news

        # 5. Geuza kuwa pairs na directions
        news.affected_pairs, news.direction_map = self._to_trading_pairs(news)

        # 6. Mark as successful
        if news.detected_assets and news.sentiment != "NEUTRAL":
            news.parse_success = True
            news.parse_reason  = f"OK: {news.detected_assets} → {news.sentiment}"

        return news

    def _detect_assets(self, text: str) -> List[str]:
        """Tambua assets ndani ya text."""
        detected = []
        text_words = re.split(r'\W+', text)

        for asset, data in SYMBOL_INTELLIGENCE.items():
            if data.get("is_macro"):
                continue   # Macro themes zinachambuliwa tofauti
            for alias in data.get("aliases", []):
                alias_words = alias.lower().split()
                if len(alias_words) == 1:
                    if alias_words[0] in text_words:
                        detected.append(asset)
                        break
                else:
                    # Multi-word alias
                    if alias.lower() in text:
                        detected.append(asset)
                        break

        return list(dict.fromkeys(detected))   # Ondoa duplicates, weka mpangilio

    def _detect_macro(self, text: str) -> Optional[str]:
        """Tambua macro themes (risk off, inflation, n.k)."""
        for theme in ["RISK_OFF", "RISK_ON", "INFLATION", "INTEREST_RATE"]:
            data = SYMBOL_INTELLIGENCE.get(theme, {})
            for alias in data.get("aliases", []):
                if alias.lower() in text:
                    return theme
        return None

    def _measure_sentiment(self, text: str) -> Tuple[str, float]:
        """
        Pima sentiment ya text.

        Returns: (sentiment_string, score)
        score: -1.0 (bearish sana) → +1.0 (bullish sana)
        """
        text_words = re.split(r'\W+', text)
        bull_count = 0
        bear_count = 0

        for word in text_words:
            if word in SENTIMENT_WORDS["bullish"]:
                bull_count += 1
            elif word in SENTIMENT_WORDS["bearish"]:
                bear_count += 1

        # Angalia maneno mazito (multi-word phrases)
        for phrase in ["rate hike", "hawkish", "strong growth", "beat expectations"]:
            if phrase in text: bull_count += 2
        for phrase in ["rate cut", "dovish", "recession", "miss expectations"]:
            if phrase in text: bear_count += 2

        total = bull_count + bear_count
        if total == 0:
            return "NEUTRAL", 0.0

        score = (bull_count - bear_count) / max(total, 1)

        if score > 0.15:
            return "BULLISH", round(score, 3)
        elif score < -0.15:
            return "BEARISH", round(score, 3)
        else:
            return "NEUTRAL", round(score, 3)

    def _is_high_impact(self, text: str) -> bool:
        """Je, habari hii ina athari kubwa kwa soko?"""
        for kw in HIGH_IMPACT_KEYWORDS:
            if kw in text:
                return True
        return False

    def _compute_confidence(self, news: ParsedNews) -> float:
        """
        Hesabu jinsi tunavyoamini uchambuzi huu.

        Vitu vinavyoongeza confidence:
        - Assets zinazojulikana zimepatikana
        - Sentiment iko wazi (si neutral)
        - High impact keywords zipo
        - Summary ipo (si title tu)

        Vitu vinavyopunguza:
        - Assets nyingi sana (confused)
        - Neutral sentiment
        - Text fupi sana
        """
        score = 0.0

        # Assets
        n_assets = len(news.detected_assets)
        if n_assets == 1:   score += 0.35   # Moja ni bora
        elif n_assets == 2: score += 0.25
        elif n_assets >= 3: score += 0.10   # Nyingi sana — confused

        # Sentiment clarity
        abs_score = abs(news.sentiment_score)
        if abs_score > 0.5:  score += 0.35
        elif abs_score > 0.3: score += 0.25
        elif abs_score > 0.1: score += 0.10

        # High impact
        if news.is_high_impact: score += 0.15

        # Summary ipo
        if len(news.summary) > 50: score += 0.10

        # Macro themes
        if news.is_macro: score += 0.05

        return round(min(1.0, score), 3)

    def _to_trading_pairs(
        self, news: ParsedNews
    ) -> Tuple[List[str], Dict[str, str]]:
        """
        Geuza uchambuzi → pairs zinazohusika na direction yao.

        Kumbuka: USD bullish ≠ EURUSD BUY
                 USD bullish = EURUSD SELL (inverse!)
        """
        affected_pairs: List[str] = []
        direction_map:  Dict[str, str] = {}

        for asset in news.detected_assets:
            data = SYMBOL_INTELLIGENCE.get(asset, {})
            if data.get("is_macro"):
                continue

            pairs     = data.get("affects", [])
            is_inv    = data.get("inverse", False)
            sentiment = news.sentiment

            for pair in pairs:
                # Hesabu direction sahihi
                if sentiment == "NEUTRAL":
                    continue

                if is_inv:
                    # USD strong → EURUSD chini (SELL), USDJPY juu (BUY)
                    if sentiment == "BULLISH":
                        # Kama pair inaanza na USD: BUY, otherwise SELL
                        direction = "BUY" if pair.startswith("USD") else "SELL"
                    else:
                        direction = "SELL" if pair.startswith("USD") else "BUY"
                else:
                    # Gold bullish → XAUUSD BUY
                    direction = "BUY" if sentiment == "BULLISH" else "SELL"

                affected_pairs.append(pair)
                direction_map[pair] = direction

        return list(dict.fromkeys(affected_pairs)), direction_map


# =============================================================================
# LAYER 4: MARKET BIAS COMPUTER — Jumla ya news zote → bias moja
# =============================================================================

class MarketBiasComputer:
    """
    Inachambua news ZOTE za session na kutoa bias moja safi.

    Kanuni: News moja haitoshi. Tunahitaji picha ya jumla.
    """

    MIN_NEWS_FOR_BIAS   = 2    # News angalau 2 ili toa bias
    MIN_BIAS_SCORE      = 0.25 # Bias lazima iwe na nguvu ya 25%+

    def compute(self, parsed_news: List[ParsedNews], session: str) -> SessionBias:
        """
        Hesabu bias ya jumla kutoka kwa news zote.

        Returns: SessionBias yenye overall_bias na confidence
        """
        bias = SessionBias(
            session     = session,
            news_count  = len(parsed_news),
            computed_at = time.time(),
        )

        # Chuja habari zilizofanikiwa tu
        good_news = [n for n in parsed_news if n.parse_success and n.is_fresh(90)]

        if len(good_news) < self.MIN_NEWS_FOR_BIAS:
            bias.overall_bias   = "UNCLEAR"
            bias.clear_enough   = False
            bias.trading_hint   = ("Habari chache — tumia uchambuzi wa price action tu")
            return bias

        # Hesabu score kwa kila asset
        asset_scores: Dict[str, List[float]] = {}
        pair_votes:   Dict[str, Dict[str, int]] = {}  # {pair: {BUY: N, SELL: N}}

        for news in good_news:
            weight = news.confidence

            for asset in news.detected_assets:
                if asset not in asset_scores:
                    asset_scores[asset] = []
                score = news.sentiment_score * weight
                asset_scores[asset].append(score)

            for pair, direction in news.direction_map.items():
                if pair not in pair_votes:
                    pair_votes[pair] = {"BUY": 0, "SELL": 0}
                pair_votes[pair][direction] += 1

        # Pata asset yenye nguvu zaidi
        asset_power: Dict[str, float] = {}
        for asset, scores in asset_scores.items():
            if scores:
                avg = sum(scores) / len(scores)
                asset_power[asset] = avg

        if not asset_power:
            bias.overall_bias = "UNCLEAR"
            bias.clear_enough = False
            return bias

        # Asset yenye nguvu zaidi
        dominant = max(asset_power.items(), key=lambda x: abs(x[1]))
        bias.dominant_asset = dominant[0]
        bias.bias_score     = round(dominant[1], 3)

        # Jina la bias
        sentiment_str = "BULLISH" if bias.bias_score > 0 else "BEARISH"
        bias.overall_bias = f"{sentiment_str}_{bias.dominant_asset}"

        # Confidence kulingana na makubaliano ya news
        if len(asset_scores.get(bias.dominant_asset, [])) > 0:
            scores_list = asset_scores[bias.dominant_asset]
            # Makubaliano = kama news zote zinaelekea upande mmoja
            same_direction = sum(1 for s in scores_list if
                                  (s > 0) == (bias.bias_score > 0))
            agreement = same_direction / len(scores_list)
            bias.confidence = round(agreement * abs(bias.bias_score), 3)

        # Je, bias iko wazi vya kutosha?
        bias.clear_enough = (
            abs(bias.bias_score) >= self.MIN_BIAS_SCORE and
            bias.confidence >= 0.35
        )

        # Trading hint
        asset_data = SYMBOL_INTELLIGENCE.get(bias.dominant_asset, {})
        affected   = asset_data.get("affects", [])[:3]

        if bias.clear_enough:
            dir_word = "PANDA" if bias.bias_score > 0 else "SHUKA"
            bias.trading_hint = (
                f"{bias.dominant_asset} {sentiment_str} "
                f"(nguvu {abs(bias.bias_score):.0%}) — "
                f"Angalia: {', '.join(affected)}"
            )
        else:
            bias.trading_hint = "Habari haziko wazi — subiri confirmation ya price"

        return bias


# =============================================================================
# LAYER 5: NEWS ADAPTOR — Unganika na AdaptiveLearning
# =============================================================================

class NewsAdaptor:
    """
    Daraja kati ya News Engine na AdaptiveLearning.

    Inabadilisha uchambuzi wa news → inputs za AdaptiveLearning:
    - confidence modifier
    - mistake risk (NEWS_TIME)
    - boost direction
    - warnings
    """

    # Vizuizi vya news kabla ya trade
    HIGH_IMPACT_PAUSE_MINUTES = 5   # Simama dakika 5 kabla/baada ya high-impact news

    def __init__(self, adaptive_engine: Optional[Any] = None):
        self._adaptive = adaptive_engine   # AdaptiveLearningEngineV2 instance

    def build_assessment(
        self,
        parsed_news    : List[ParsedNews],
        session_bias   : SessionBias,
        session_profile: SessionProfile,
    ) -> NewsAssessment:
        """
        Jenga NewsAssessment kamili kutoka kwa data zote.

        Hii ndiyo function inayoitwa na TRADE_EXECUTOR kila cycle.
        """
        sess_name = session_profile.session.value

        assessment = NewsAssessment(
            session             = sess_name,
            session_trusts_news = session_profile.trust_news,
            news_weight         = session_profile.news_weight,
            session_bias        = session_bias,
            news_count          = len(parsed_news),
            parsed_news         = parsed_news,
        )

        # Kama session haitegemei news → fallback mode mara moja
        if not session_profile.trust_news:
            assessment.fallback_mode   = True
            assessment.confidence_modifier = 0.0
            assessment.warnings.append(
                f"ℹ️ {sess_name}: Mfumo unatumia price action tu (news hazisaidii session hii)"
            )
            return assessment

        # Angalia high-impact news
        high_impact = [n for n in parsed_news if n.is_high_impact and n.is_fresh(30)]
        if high_impact:
            assessment.high_impact_detected = True
            assessment.high_impact_news     = [n.title[:80] for n in high_impact]
            assessment.warnings.append(
                f"⚠️ HIGH IMPACT NEWS: {len(high_impact)} habari muhimu zimepatikana"
            )

            # Kama high impact na haieleweki vizuri → simama kidogo
            unclear = [n for n in high_impact if n.confidence < 0.50]
            if unclear:
                assessment.should_pause_trading = True
                assessment.news_mistake_risk    = MistakeType.NEWS_TIME if _ADAPTIVE else "NEWS_TIME"
                assessment.warnings.append(
                    "⛔ Habari muhimu haieleweki vizuri — subiri dakika 5"
                )

        # Confidence modifier kutoka kwa session bias
        if session_bias.clear_enough:
            # Bias iko wazi → modifier kulingana na nguvu
            mod = session_bias.bias_score * session_profile.news_weight * 0.25
            assessment.confidence_modifier = round(max(-0.20, min(0.20, mod)), 3)

            # Direction inayosaidiwa na news
            if "BULLISH" in session_bias.overall_bias:
                assessment.boost_direction = "BUY"
            elif "BEARISH" in session_bias.overall_bias:
                assessment.boost_direction = "SELL"

        elif session_bias.overall_bias == "UNCLEAR":
            # Habari haziko wazi → fallback
            assessment.fallback_mode = True
            assessment.warnings.append(
                "ℹ️ Habari haziko wazi — mfumo unatumia uchambuzi wa kawaida"
            )

        # Macro themes — risk off/on zinaathiri zaidi
        macro_news = [n for n in parsed_news if n.is_macro and n.is_fresh(60)]
        for mn in macro_news:
            if "RISK_OFF" in mn.detected_assets:
                assessment.warnings.append("⚠️ RISK OFF: Safe havens zinapanda (Gold, USD, JPY)")
            elif "RISK_ON" in mn.detected_assets:
                assessment.warnings.append("ℹ️ RISK ON: Risk assets zinapanda (AUD, NZD, Stocks)")

        return assessment

    def get_boost_for_adaptive(
        self,
        assessment     : NewsAssessment,
        signal_direction: str,
        symbol         : str,
    ) -> float:
        """
        Toa boost ya mwisho kwa AdaptiveLearning.

        Hii inaongezwa (au kuondolewa) kwenye adaptive boost ya kawaida.
        Kiwango: -0.10 → +0.10 (ndogo — news ni msaada tu, si maamuzi)
        """
        if assessment.fallback_mode:
            return 0.0   # Hakuna mabadiliko — mfumo wa kawaida

        # Confidence modifier ya news (iliyohesabiwa tayari)
        raw = assessment.confidence_modifier

        # Punguza kama direction haikubaliani
        if assessment.boost_direction and assessment.boost_direction != signal_direction:
            raw = -abs(raw) * 0.5   # Punguza kidogo tu

        # Zuia kutoka -0.10 → +0.10 (kiwango kidogo intentionally)
        return round(max(-0.10, min(0.10, raw)), 3)

    def record_to_adaptive(
        self,
        trade_data     : Dict[str, Any],
        assessment     : NewsAssessment,
    ) -> None:
        """
        Baada ya trade kufungwa, weka kumbukumbu kwa AdaptiveLearning.

        Hii inafundisha AdaptiveLearning jinsi news inavyoathiri matokeo.
        """
        if not self._adaptive:
            return

        # Ongeza news context kwenye trade data
        enhanced = dict(trade_data)
        enhanced["news_session_bias"]   = assessment.session_bias.overall_bias if assessment.session_bias else "UNKNOWN"
        enhanced["news_confidence"]     = assessment.session_bias.confidence if assessment.session_bias else 0.0
        enhanced["news_fallback_mode"]  = assessment.fallback_mode
        enhanced["news_high_impact"]    = assessment.high_impact_detected

        # Kama ilifanyika wakati wa high-impact news na ilishindwa
        if (assessment.high_impact_detected and
            trade_data.get("pnl_usd", 0) < 0 and
            not assessment.fallback_mode):
            enhanced.setdefault("mistakes", [])
            enhanced["mistakes"].append(MistakeType.NEWS_TIME)

        try:
            self._adaptive.record_outcome(enhanced)
        except Exception as e:
            logger.debug("NewsAdaptor.record_to_adaptive error: %s", e)


# =============================================================================
# MAIN: NEWS INTELLIGENCE ENGINE — Injini Kuu
# =============================================================================

class NewsIntelligenceEngine:
    """
    Injini kuu ya habari — inachanganya layers zote 5.

    Hii ndiyo class unayoitumia kwenye TRADE_EXECUTOR:

        news_engine = NewsIntelligenceEngine(adaptive_engine=learning)
        assessment  = news_engine.get_assessment()

        # Kisha kwa kila signal:
        final_confidence = assessment.get_confidence_for_signal(
            signal_direction = "BUY",
            symbol           = "XAUUSDm",
            base_confidence  = 0.72,
        )

    Kanuni ya msingi (MUHIMU):
    ─────────────────────────
    News Engine HAIZUII mfumo. Inasaidia tu.
    Kama habari haieleweki → fallback_mode=True → mfumo unaendelea kawaida.
    """

    REFRESH_INTERVAL_MINUTES = 15   # Refresh habari kila dakika 15

    def __init__(self, adaptive_engine: Optional[Any] = None):
        self._fetcher  = NewsFetcher()
        self._parser   = NewsParser()
        self._bias_cpu = MarketBiasComputer()
        self._adaptor  = NewsAdaptor(adaptive_engine)

        self._last_assessment: Optional[NewsAssessment] = None
        self._last_assess_time: float = 0.0
        self._lock = threading.Lock()

        logger.info(
            "NewsIntelligenceEngine v1.0 imeanzishwa | "
            "feedparser=%s | requests=%s | adaptive=%s",
            _FEEDPARSER, _REQUESTS, _ADAPTIVE
        )

    def get_assessment(self, force_refresh: bool = False) -> NewsAssessment:
        """
        Pata tathmini kamili ya news kwa wakati huu.

        Inaweza kuitwa kila cycle ya TRADE_EXECUTOR — ina cache ndani yake.
        """
        with self._lock:
            # Cache ya dakika 15
            age = (time.time() - self._last_assess_time) / 60
            if (not force_refresh and
                    self._last_assessment and
                    age < self.REFRESH_INTERVAL_MINUTES):
                return self._last_assessment

            # Pata session ya sasa
            now             = SessionClock.utc_now()
            session_profile = SessionClock.get_profile(now)
            sess_name       = session_profile.session.value

            logger.info("NewsEngine: Refresh — Session=%s | Trust=%s | Weight=%.0f%%",
                        sess_name, session_profile.trust_news,
                        session_profile.news_weight * 100)

            # Kama session haitegemei news → rudi mara moja bila kupiga FXStreet
            if not session_profile.trust_news:
                assessment = NewsAssessment(
                    session             = sess_name,
                    session_trusts_news = False,
                    news_weight         = session_profile.news_weight,
                    fallback_mode       = True,
                    assessed_at         = time.time(),
                )
                assessment.warnings.append(
                    f"ℹ️ {sess_name} session — news hazisaidii, "
                    f"tumia uchambuzi wa price action"
                )
                self._last_assessment = assessment
                self._last_assess_time = time.time()
                return assessment

            # Soma habari
            raw_articles = self._fetcher.fetch(force=force_refresh)

            # Chambua kila habari
            parsed_news: List[ParsedNews] = []
            for article in raw_articles[:30]:   # Max 30 habari
                try:
                    pn = self._parser.parse(article)
                    parsed_news.append(pn)
                except Exception as e:
                    logger.debug("Parser error: %s", e)

            successful = [n for n in parsed_news if n.parse_success]
            logger.info(
                "NewsEngine: %d/%d habari zimechambuliwa vizuri | Session=%s",
                len(successful), len(parsed_news), sess_name
            )

            # Hesabu bias ya jumla
            session_bias = self._bias_cpu.compute(successful, sess_name)

            # Jenga assessment
            assessment = self._adaptor.build_assessment(
                parsed_news     = successful,
                session_bias    = session_bias,
                session_profile = session_profile,
            )

            self._last_assessment  = assessment
            self._last_assess_time = time.time()

            # Log matokeo
            self._log_assessment(assessment)

            return assessment

    def get_confidence_for_signal(
        self,
        signal_direction: str,
        symbol          : str,
        base_confidence : float,
    ) -> float:
        """
        Shortcut — pata confidence iliyorekebishwa na news kwa signal fulani.

        Unaweza kuita hii moja kwa moja bila kuhifadhi assessment.
        """
        assessment = self.get_assessment()
        return assessment.get_confidence_for_signal(
            signal_direction = signal_direction,
            symbol           = symbol,
            base_confidence  = base_confidence,
        )

    def get_boost_for_adaptive(
        self,
        signal_direction: str,
        symbol          : str,
    ) -> float:
        """Pata news boost kwa AdaptiveLearning."""
        assessment = self.get_assessment()
        return self._adaptor.get_boost_for_adaptive(
            assessment       = assessment,
            signal_direction = signal_direction,
            symbol           = symbol,
        )

    def record_trade_outcome(self, trade_data: Dict[str, Any]) -> None:
        """
        Baada ya trade kufungwa → weka kumbukumbu na news context.
        Iitwe na TRADE_EXECUTOR baada ya kila trade.
        """
        if self._last_assessment:
            self._adaptor.record_to_adaptive(trade_data, self._last_assessment)

    def get_session_summary(self) -> str:
        """Maelezo mfupi ya hali ya sasa — kwa logs na Telegram."""
        assessment = self.get_assessment()
        profile    = SessionClock.get_profile()
        bias       = assessment.session_bias
        now        = SessionClock.utc_now()

        lines = [
            f"📰 NEWS ENGINE — {assessment.session}",
            f"   Wakati: {now.strftime('%H:%M')} UTC",
            f"   News weight: {profile.news_weight:.0%}",
            f"   Trust news: {'✅' if profile.trust_news else '❌'}",
        ]

        if bias and bias.clear_enough:
            lines.append(f"   Bias: {bias.overall_bias} ({bias.bias_score:+.2f})")
            lines.append(f"   💡 {bias.trading_hint}")
        elif assessment.fallback_mode:
            lines.append("   Bias: UNCLEAR → Price action tu")

        if assessment.high_impact_detected:
            lines.append(f"   ⚠️ High Impact: {len(assessment.high_impact_news)} habari")
        if assessment.should_pause_trading:
            lines.append("   ⛔ SUBIRI — Habari muhimu haieleweki")

        mins_left = SessionClock.minutes_to_next_session()
        lines.append(f"   Session inayofuata: ~{mins_left} dak")

        return "\n".join(lines)

    def _log_assessment(self, a: NewsAssessment) -> None:
        """Log matokeo kwa logger."""
        bias_str = "FALLBACK"
        if a.session_bias and a.session_bias.clear_enough:
            bias_str = a.session_bias.overall_bias

        logger.info(
            "NewsAssessment | Session=%s | Bias=%s | Modifier=%+.3f | "
            "HighImpact=%s | Fallback=%s | News=%d",
            a.session, bias_str, a.confidence_modifier,
            a.high_impact_detected, a.fallback_mode, a.news_count
        )
        for w in a.warnings:
            logger.info("  → %s", w)


# =============================================================================
# CONVENIENCE FUNCTION — Rahisi kuunganika na TRADE_EXECUTOR
# =============================================================================

_global_engine: Optional[NewsIntelligenceEngine] = None
_engine_lock   = threading.Lock()


def get_news_engine(adaptive_engine: Optional[Any] = None) -> NewsIntelligenceEngine:
    """
    Pata (au unda) News Engine moja ya global.

    Tumia hii ndani ya TRADE_EXECUTOR ili engine moja ishirikiwe na mfumo wote:

        from NEWS_ENGINE import get_news_engine
        news = get_news_engine(adaptive_engine=self._learning)
    """
    global _global_engine
    with _engine_lock:
        if _global_engine is None:
            _global_engine = NewsIntelligenceEngine(adaptive_engine)
        return _global_engine


# =============================================================================
# JINSI YA KUUNGANISHA NA TRADE_EXECUTOR (mfano)
# =============================================================================
#
#  Ndani ya TradeExecutorPro.__init__():
#  ─────────────────────────────────────
#     from NEWS_ENGINE import get_news_engine
#     self._news = get_news_engine(adaptive_engine=self._learning)
#
#
#  Ndani ya TradeExecutorPro._full_cycle():
#  ─────────────────────────────────────────
#     # Kabla ya scan — pata news assessment
#     news_ctx = self._news.get_assessment()
#
#     # Kama news inasema simama → zuia trades mpya tu
#     if news_ctx.should_pause_trading:
#         logger.warning("NewsEngine: Simama — high impact news haieleweki")
#         # Lakini position monitoring inaendelea!
#
#     # ... baadaye kwenye execution:
#     final_conf = news_ctx.get_confidence_for_signal(
#         signal_direction = sd.direction,
#         symbol           = sym,
#         base_confidence  = sd.confidence,
#     )
#     # Tumia final_conf badala ya sd.confidence
#
#
#  Ndani ya TradeExecutorPro._monitor_cycle() baada ya kufunga trade:
#  ──────────────────────────────────────────────────────────────────
#     self._news.record_trade_outcome({
#         "symbol"   : trade.symbol,
#         "direction": trade.direction,
#         "session"  : trade.session,
#         "pnl_usd"  : trade.pnl_usd,
#         "won"      : trade.pnl_usd > 0,
#         ...
#     })
#
# =============================================================================


# =============================================================================
# MAIN — Majaribio ya haraka
# =============================================================================

if __name__ == "__main__":
    print("\n" + "═" * 70)
    print("  📰 NANOBOT AI — NEWS INTELLIGENCE ENGINE v1.0")
    print("  Majaribio ya haraka")
    print("═" * 70)

    # Anza engine
    engine = NewsIntelligenceEngine()

    # Session ya sasa
    now     = SessionClock.utc_now()
    profile = SessionClock.get_profile(now)
    print(f"\n  🕐 Wakati wa sasa: {now.strftime('%H:%M')} UTC")
    print(f"  📊 Session: {profile.session.value}")
    print(f"  📰 News level: {profile.news_level}")
    print(f"  ⚖️  News weight: {profile.news_weight:.0%}")
    print(f"  ✅ Trust news: {profile.trust_news}")
    print(f"  📝 {profile.description}")

    # Pata assessment
    print(f"\n  📡 Inasoma habari kutoka FXStreet...")
    assessment = engine.get_assessment()

    print(f"\n  📋 Matokeo:")
    print(f"     Session:     {assessment.session}")
    print(f"     News count:  {assessment.news_count}")
    print(f"     Fallback:    {assessment.fallback_mode}")

    if assessment.session_bias:
        b = assessment.session_bias
        print(f"     Bias:        {b.overall_bias}")
        print(f"     Bias score:  {b.bias_score:+.3f}")
        print(f"     Confidence:  {b.confidence:.1%}")
        print(f"     Clear:       {b.clear_enough}")
        print(f"     Hint:        {b.trading_hint}")

    print(f"     Modifier:    {assessment.confidence_modifier:+.3f}")
    print(f"     Boost dir:   {assessment.boost_direction or 'NONE'}")
    print(f"     High impact: {assessment.high_impact_detected}")
    print(f"     Pause:       {assessment.should_pause_trading}")

    if assessment.warnings:
        print(f"\n  ⚠️  Maonyo:")
        for w in assessment.warnings:
            print(f"     {w}")

    # Mfano wa signal
    print(f"\n  📊 Mfano — Signal SELL XAUUSD confidence 0.72:")
    final_conf = assessment.get_confidence_for_signal("SELL", "XAUUSD", 0.72)
    print(f"     Confidence ya mwanzo: 0.72")
    print(f"     Confidence ya mwisho: {final_conf:.3f}")
    delta = final_conf - 0.72
    arrow = "⬆️" if delta > 0.001 else ("⬇️" if delta < -0.001 else "➡️")
    print(f"     Mabadiliko:          {delta:+.3f} {arrow}")

    # Summary
    print(f"\n{engine.get_session_summary()}")

    # Session timeline
    print(f"\n  📅 Sessions (UTC):")
    sessions_info = [
        ("03:00–09:59", TradingSession.ASIA),
        ("10:00–12:59", TradingSession.PRE_LONDON),
        ("13:00–15:59", TradingSession.LONDON),
        ("16:00–19:59", TradingSession.NY_OVL),
        ("20:00–22:59", TradingSession.NEW_YORK),
        ("23:00–02:59", TradingSession.OFF),
    ]
    for time_range, sess in sessions_info:
        p = SESSION_PROFILES[sess]
        active = "◀ SASA" if p.session == profile.session else ""
        trust  = "✅" if p.trust_news else "❌"
        print(f"     {time_range}  {sess.value:15} | {p.news_level:10} | "
              f"Weight:{p.news_weight:.0%} | Trust:{trust} {active}")

    print("\n" + "═" * 70)
    print("  ✅ NEWS_ENGINE.py imepakiwa bila makosa")
    print("═" * 70 + "\n")
