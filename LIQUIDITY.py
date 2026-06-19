"""
LIQUIDITY.py — Smart Liquidity Analyzer

Class-based module designed to centralize all liquidity-related analysis used by
an SMC + algorithmic trading stack.

Requirements: pandas, numpy, datetime

Expected input DataFrame columns:
    ['time','open','high','low','close','tick_volume','spread']

This file implements deterministic, explainable heuristics to identify market
liquidity behavior and structure useful for signal fusion:
- wick-based liquidity sweeps
- internal vs external liquidity probes
- accumulation / distribution
- imbalance zones (IMB) via price binning
- premium / discount band identification
- volatility regime classification (ATR percentile)
- liquidity pools heatmap (volume by price bin)
- directional liquidity pressure estimate
- order-flow shift detection (change in buy/sell dominance)
- consolidated liquidity snapshot for downstream fusion

Each public method has detailed docstrings explaining heuristics, outputs,
and usage notes.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Optional, Dict, Any, Tuple, List

# ---------------------------- Utilities ----------------------------

def _ensure_length(df: pd.DataFrame, n: int) -> bool:
    """Return True if dataframe has at least n rows."""
    return df is not None and len(df) >= n

def _safe_rolling_mean(series: pd.Series, window: int) -> float:
    """Safe rolling mean: if series shorter than window, return simple mean."""
    if len(series) < window:
        return float(series.mean())
    return float(series.rolling(window).mean().iloc[-1])


# ------------------------- Liquidity Analyzer ----------------------

class LiquidityAnalyzer:
    """
    Class encapsulating liquidity detection methods.

    The class is stateless — methods operate on the provided DataFrame and return
    diagnostic dictionaries. This keeps the analyzer thread-safe and simple to
    use in backtests or live environments.

    Example:
        la = LiquidityAnalyzer(default_lookback=50)
        snapshot = la.detect_liquidity_engine_snapshot(df)

    Parameters
    ----------
    default_lookback : int
        Default number of candles used for lookbacks in heuristics. Can be
        overridden per-method.
    """

    def __init__(self, default_lookback: int = 50):
        self.default_lookback = default_lookback

    # -------------------- low-level helpers ---------------------
    def compute_atr(self, df: pd.DataFrame, lookback: Optional[int] = None) -> float:
        """
        Approximate ATR (average true range) using high-low over `lookback`.

        Returns
        -------
        float: ATR approximated as SMA of (high-low).

        Notes
        -----
        - Lightweight ATR without full true-range formula (keeps speed).
        - If df shorter than lookback, falls back to mean(high-low).
        """
        if lookback is None:
            lookback = min(self.default_lookback, max(14, len(df)//10))
        if not _ensure_length(df, lookback):
            return float((df['high'] - df['low']).mean())
        return float((df['high'] - df['low']).rolling(lookback).mean().iloc[-1])

    def recent_high_low(self, df: pd.DataFrame, lookback: Optional[int] = None) -> Tuple[float, float]:
        """
        Return recent high and low over a lookback window (excluding the current candle).

        Helper used by many detectors that compare current candle's wicks vs recent extremes.
        """
        if lookback is None:
            lookback = self.default_lookback
        chunk = df['high'].iloc[-(lookback+1):-1]
        chunk_low = df['low'].iloc[-(lookback+1):-1]
        return float(chunk.max()), float(chunk_low.min())

    # -------------------- legacy-compatible methods ----------------
    def detect_liquidity_sweeps(self, df: pd.DataFrame, lookback: Optional[int] = None,
                                wick_factor: float = 0.6) -> Dict[str, Any]:
        """
        Detect approximate liquidity sweeps (wick probes beyond recent extremes).

        Heuristic
        ---------
        - Compute recent high/low across `lookback` candles (excluding the current).
        - Measure how far current candle's wick extends beyond those extremes.
        - Scale required wick extension by ATR (wick_factor * ATR) for volatility adaptiveness.
        - Require recovery close: wick pierces then candle closes back (indicates liquidity grab).

        Returns
        -------
        dict:
            {
                "BUY": bool,
                "SELL": bool,
                "sweep_index": int or None,
                "details": {type, wick_below_amt/wick_above_amt, atr}
            }

        Usage notes
        -----------
        - BUY True: buy-side sweep (wick below recent low then bullish close).
        - SELL True: sell-side sweep (wick above recent high then bearish close).
        - Use details to compute significance/size; feed into signal fusion.
        """
        if lookback is None:
            lookback = self.default_lookback
        out = {"BUY": False, "SELL": False, "sweep_index": None, "details": {}}
        if not _ensure_length(df, lookback + 2):
            return out

        recent_high, recent_low = self.recent_high_low(df, lookback)
        curr = df.iloc[-1]
        atr = self.compute_atr(df, lookback)
        if atr <= 0:
            atr = max(1e-6, recent_high - recent_low)

        wick_below_amt = recent_low - float(curr['low'])
        wick_above_amt = float(curr['high']) - recent_high

        # Buy-side sweep
        if wick_below_amt > (wick_factor * atr) and curr['close'] > curr['open']:
            out['BUY'] = True
            out['sweep_index'] = len(df) - 1
            out['details']['type'] = 'buy_wick_probe'
            out['details']['wick_below_amt'] = wick_below_amt
            out['details']['atr'] = atr

        # Sell-side sweep
        if wick_above_amt > (wick_factor * atr) and curr['close'] < curr['open']:
            out['SELL'] = True
            out['sweep_index'] = len(df) - 1
            out['details']['type'] = 'sell_wick_probe'
            out['details']['wick_above_amt'] = wick_above_amt
            out['details']['atr'] = atr

        return out

    def detect_internal_external_liquidity(self, df: pd.DataFrame, lookback: Optional[int] = None) -> Dict[str, bool]:
        """
        Distinguish internal-range probes from external-range probes.

        Internal probe: wick penetrates into central quantile (e.g., <20% or >80%) and candle recovers.
        External probe: candle breaks beyond global min/max of lookback (stronger sweep).

        Returns
        -------
        dict: {'internal_buy','internal_sell','external_buy','external_sell'} booleans.
        """
        if lookback is None:
            lookback = self.default_lookback
        out = {"internal_buy": False, "internal_sell": False, "external_buy": False, "external_sell": False}
        if not _ensure_length(df, lookback + 2):
            return out

        highs = df['high'].iloc[-(lookback+1):-1]
        lows = df['low'].iloc[-(lookback+1):-1]
        internal_high = float(highs.quantile(0.8))
        internal_low = float(lows.quantile(0.2))
        global_high = float(highs.max())
        global_low = float(lows.min())
        curr = df.iloc[-1]

        if curr['low'] < internal_low and curr['close'] > curr['open']:
            out['internal_buy'] = True
        if curr['high'] > internal_high and curr['close'] < curr['open']:
            out['internal_sell'] = True

        if curr['low'] < global_low:
            out['external_buy'] = True
        if curr['high'] > global_high:
            out['external_sell'] = True

        return out

    def detect_kill_zone(self, now_dt: datetime, sessions: Optional[List[Tuple[int, int]]] = None) -> bool:
        """
        Kill Zone: return True if provided datetime (now_dt) is within configured trading windows.

        Parameters
        ----------
        now_dt : datetime
            Current timestamp (use timezone-aware datetime in real systems).
        sessions : list of (start_hour, end_hour)
            Allowed sessions in integer hours (UTC). Default covers standard SMC kill zones:
            - London open: 07:00-09:00 UTC
            - New York open: 12:00-14:00 UTC
            Pass custom sessions to override.

        Returns
        -------
        bool: True if inside any session interval.
        """
        if sessions is None:
            sessions = [(7, 9), (12, 14)]
        hour = now_dt.hour
        for (sh, eh) in sessions:
            if sh <= hour <= eh:
                return True
        return False

    def detect_acc_dist(self, df: pd.DataFrame, lookback: Optional[int] = None, vol_factor: float = 1.0) -> Dict[str, bool]:
        """
        Approximate accumulation / distribution detection.

        Heuristic
        ---------
        - Accumulation: recent price range compressed (recent_range < long-term average range * 0.7)
                        while volume rises (recent_vol > avg_vol * vol_factor)
        - Distribution: recent range expanded while volume rises
        - Manipulation: last candle has large range (>2x ATR) and volume spike

        Returns
        -------
        dict: {'Accumulation', 'Distribution', 'Manipulation'} booleans.

        Usage notes
        -----------
        - Use Accumulation indicator to bias for buys inside discount zones.
        - Use Distribution indicator to bias for sells inside premium zones.
        """
        if lookback is None:
            lookback = max(20, self.default_lookback // 2)
        out = {"Accumulation": False, "Distribution": False, "Manipulation": False}
        if not _ensure_length(df, lookback * 2):
            return out

        ranges = (df['high'] - df['low']).rolling(lookback).mean().iloc[-1]
        recent_range = float(df['high'].iloc[-lookback:].mean() - df['low'].iloc[-lookback:].mean())
        avg_vol = df['tick_volume'].rolling(lookback).mean().iloc[-1]
        recent_vol = float(df['tick_volume'].iloc[-lookback:].mean())

        if recent_range < (ranges * 0.7) and recent_vol > (avg_vol * vol_factor):
            out['Accumulation'] = True
        if recent_range > (ranges * 1.3) and recent_vol > (avg_vol * vol_factor):
            out['Distribution'] = True

        # manipulation heuristic
        atr = self.compute_atr(df, lookback)
        last = df.iloc[-1]
        if (last['high'] - last['low']) > (2 * atr) and last['tick_volume'] > (avg_vol * 1.5):
            out['Manipulation'] = True

        return out

    # -------------------- Advanced liquidity features ----------------
    def detect_imbalance_zones(self, df: pd.DataFrame, lookback: Optional[int] = None,
                               grid_bins: int = 50, min_visits: int = 1) -> List[Dict[str, Any]]:
        """
        Find imbalance pockets by binning price range into `grid_bins` and counting visits.

        Heuristic
        ---------
        - We discretize the recent price range into bins.
        - For each candle, we increment the bin corresponding to the candle mid-price.
        - We measure 'imbalance' as wick-dominance relative to body (large reversed wicks add imbalance).
        - Zones with low visits but high imbalance score are likely fair-value gaps / liquidity pockets.

        Returns
        -------
        list of dicts:
            [{'price_low':..., 'price_high':..., 'visits':..., 'imbalance_score':...}, ...]
            Sorted by imbalance_score descending.
        """
        if lookback is None:
            lookback = self.default_lookback
        if not _ensure_length(df, lookback + 2):
            return []

        window_df = df.iloc[-(lookback+1):-1].copy()
        high = float(window_df['high'].max())
        low = float(window_df['low'].min())
        if high == low:
            return []

        bins = np.linspace(low, high, grid_bins + 1)
        visits = np.zeros(grid_bins, dtype=int)
        imbalance = np.zeros(grid_bins, dtype=float)

        # Count visits and compute simple imbalance proxy (wick vs body)
        for _, row in window_df.iterrows():
            mid = (row['high'] + row['low']) / 2.0
            idx = np.searchsorted(bins, mid) - 1
            idx = max(0, min(grid_bins - 1, idx))
            visits[idx] += 1
            body = abs(row['close'] - row['open'])
            wick = (row['high'] - row['low']) - body
            imbalance[idx] += max(0.0, wick - body)  # wick-dominant increases imbalance

        zones = []
        for i in range(grid_bins):
            if visits[i] <= min_visits:
                score = float(imbalance[i])
                price_low = float(bins[i])
                price_high = float(bins[i+1])
                zones.append({
                    'price_low': price_low,
                    'price_high': price_high,
                    'visits': int(visits[i]),
                    'imbalance_score': score
                })
        zones = sorted(zones, key=lambda z: z['imbalance_score'], reverse=True)
        return zones

    def detect_premium_discount_zones(self, df: pd.DataFrame, lookback: Optional[int] = None,
                                      top_pct: float = 0.2, bottom_pct: float = 0.2) -> Dict[str, float]:
        """
        Compute premium / discount numeric bands based on recent range.

        Returns
        -------
        dict: {'premium_level', 'discount_level', 'mid', 'range'}

        Notes
        -----
        - premium_level: price above which market is considered 'premium' (sell bias)
        - discount_level: price below which market is 'discount' (buy bias)
        - mid: center of recent range
        - range: numeric range size
        """
        if lookback is None:
            lookback = self.default_lookback
        if not _ensure_length(df, lookback + 2):
            return {}
        recent = df.iloc[-(lookback+1):-1]
        r_high = float(recent['high'].max())
        r_low = float(recent['low'].min())
        rng = r_high - r_low
        premium = r_high - rng * top_pct
        discount = r_low + rng * bottom_pct
        mid = r_low + rng * 0.5
        return {'premium_level': premium, 'discount_level': discount, 'mid': mid, 'range': rng}

    def detect_volatility_regime(self, df: pd.DataFrame, lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        Classify volatility regime: 'LOW', 'MEDIUM', 'HIGH' using ATR percentiles over a longer window.

        Returns
        -------
        dict: {'regime': str, 'atr': float, 'percentile': float}

        Notes
        -----
        - Percentile computed as fraction of historical ATR values below the current ATR.
        - Regime mapping via tertiles; adjust thresholds if needed.
        """
        if lookback is None:
            lookback = max(50, self.default_lookback)
        if not _ensure_length(df, lookback * 2):
            return {'regime': 'UNKNOWN', 'atr': 0.0, 'percentile': 0.0}

        atr_series = (df['high'] - df['low']).rolling(lookback).mean().dropna()
        current_atr = float(atr_series.iloc[-1])
        perc = float((atr_series < current_atr).mean())
        if perc < 0.33:
            regime = 'LOW'
        elif perc < 0.66:
            regime = 'MEDIUM'
        else:
            regime = 'HIGH'
        return {'regime': regime, 'atr': current_atr, 'percentile': perc}

    def detect_liquidity_pools_map(self, df: pd.DataFrame, lookback: Optional[int] = None,
                                   bins: int = 100) -> Dict[str, Any]:
        """
        Build a liquidity 'heatmap' by counting visits in price bins and summing tick_volume.

        Returns
        -------
        dict:
            {
                'bins': edges_array,
                'visits': visits_array,
                'volumes': volumes_array,
                'top_zones': [{'price_low', 'price_high', 'visits', 'volume'}, ...]
            }

        Notes
        -----
        - top_zones gives the top 5 price bins by traded tick_volume within lookback.
        - Useful to identify price levels where institutions have concentrated volume.
        """
        if lookback is None:
            lookback = self.default_lookback
        if not _ensure_length(df, lookback + 2):
            return {}

        window = df.iloc[-(lookback+1):-1]
        high = float(window['high'].max())
        low = float(window['low'].min())
        if high == low:
            return {}

        edges = np.linspace(low, high, bins + 1)
        visits = np.zeros(bins, dtype=int)
        volumes = np.zeros(bins, dtype=float)

        for _, row in window.iterrows():
            price = float(row['close'])
            idx = np.searchsorted(edges, price) - 1
            idx = max(0, min(bins - 1, idx))
            visits[idx] += 1
            volumes[idx] += float(row.get('tick_volume', 0.0))

        top_idx = np.argsort(volumes)[-5:][::-1]
        top_zones = []
        for i in top_idx:
            top_zones.append({'price_low': float(edges[i]), 'price_high': float(edges[i+1]),
                              'visits': int(visits[i]), 'volume': float(volumes[i])})

        return {'bins': edges, 'visits': visits, 'volumes': volumes, 'top_zones': top_zones}

    def detect_liquidity_pressure(self, df: pd.DataFrame, lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        Approximate directional liquidity pressure by summing 'buy-like' vs 'sell-like' candle volumes.

        Heuristic:
          - close > open -> buy-like
          - close < open -> sell-like

        Returns
        -------
        dict: {'buy_volume': float, 'sell_volume': float, 'pressure': float}

        Notes
        -----
        - pressure = (buy_volume - sell_volume) / (buy_volume + sell_volume)
          ranges from -1 (all sell) to +1 (all buy).
        - Use pressure as bias input for AI fusion or signal weighting.
        """
        if lookback is None:
            lookback = self.default_lookback
        if not _ensure_length(df, lookback + 2):
            return {'buy_volume': 0.0, 'sell_volume': 0.0, 'pressure': 0.0}

        window = df.iloc[-(lookback+1):-1]
        buy_vol = float(window.loc[window['close'] > window['open'], 'tick_volume'].sum())
        sell_vol = float(window.loc[window['close'] < window['open'], 'tick_volume'].sum())
        total = buy_vol + sell_vol
        pressure = 0.0
        if total > 0:
            pressure = (buy_vol - sell_vol) / total
        return {'buy_volume': buy_vol, 'sell_volume': sell_vol, 'pressure': pressure}

    def detect_order_flow_shift(self, df: pd.DataFrame, lookback: Optional[int] = None,
                                change_threshold: float = 0.25) -> Dict[str, Any]:
        """
        Detect significant shifts in order-flow dominance by comparing two adjacent halves.

        Heuristic:
        - Split lookback into two halves: earlier (w1) and recent (w2).
        - Compute buy-sell volume score for each half: score = (buy - sell) / (buy + sell)
        - delta = score_w2 - score_w1; if |delta| > change_threshold => significant shift.

        Returns
        -------
        dict: {'shift': bool, 'from': 'BUY'|'SELL'|'NONE', 'to': 'BUY'|'SELL'|'NONE', 'delta': float}
        """
        if lookback is None:
            lookback = self.default_lookback
        if not _ensure_length(df, lookback * 2):
            return {'shift': False, 'from': 'NONE', 'to': 'NONE', 'delta': 0.0}

        half = lookback
        w1 = df.iloc[-(2*half+1):-(half+1)]
        w2 = df.iloc[-(half+1):-1]

        buy1 = float(w1.loc[w1['close'] > w1['open'], 'tick_volume'].sum())
        sell1 = float(w1.loc[w1['close'] < w1['open'], 'tick_volume'].sum())
        buy2 = float(w2.loc[w2['close'] > w2['open'], 'tick_volume'].sum())
        sell2 = float(w2.loc[w2['close'] < w2['open'], 'tick_volume'].sum())

        score1 = (buy1 - sell1) / (buy1 + sell1 + 1e-9)
        score2 = (buy2 - sell2) / (buy2 + sell2 + 1e-9)
        delta = score2 - score1

        res = {'shift': False, 'from': 'NONE', 'to': 'NONE', 'delta': float(delta)}
        if abs(delta) > change_threshold:
            res['shift'] = True
            res['from'] = 'BUY' if score1 > 0 else 'SELL'
            res['to'] = 'BUY' if score2 > 0 else 'SELL'
        return res

    def detect_liquidity_engine_snapshot(self, df: pd.DataFrame, lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        Produce a consolidated snapshot aggregating multiple liquidity indicators.

        Returns
        -------
        dict containing:
          - sweep: result of detect_liquidity_sweeps
          - internal_external: result of detect_internal_external_liquidity
          - acc_dist: result of detect_acc_dist
          - imbalance_zones: top imbalance zones (list)
          - premium_discount: premium/discount numeric bands
          - volatility: volatility regime
          - pools_top_zones: top liquidity pool zones by volume
          - pressure: directional liquidity pressure
          - order_flow_shift: order-flow shift summary

        Usage
        -----
        - Snapshot is intended for downstream signal fusion (e.g., SIGNALS.py)
          and for logging / visual analysis in backtests.
        """
        if lookback is None:
            lookback = self.default_lookback

        snapshot = {}
        snapshot['sweep'] = self.detect_liquidity_sweeps(df, lookback=lookback)
        snapshot['internal_external'] = self.detect_internal_external_liquidity(df, lookback=lookback)
        snapshot['acc_dist'] = self.detect_acc_dist(df, lookback=max(20, lookback//2))
        imb = self.detect_imbalance_zones(df, lookback=lookback, grid_bins=40, min_visits=2)
        snapshot['imbalance_zones'] = imb[:3]
        snapshot['premium_discount'] = self.detect_premium_discount_zones(df, lookback=lookback)
        snapshot['volatility'] = self.detect_volatility_regime(df, lookback=max(30, lookback))
        snapshot['pools_top_zones'] = self.detect_liquidity_pools_map(df, lookback=lookback, bins=80).get('top_zones', [])
        snapshot['pressure'] = self.detect_liquidity_pressure(df, lookback=lookback)
        snapshot['order_flow_shift'] = self.detect_order_flow_shift(df, lookback=lookback)
        return snapshot


# -------------------- Module-level wrappers (backwards compatibility) ----------------

def detect_liquidity_sweeps(df: pd.DataFrame, **kwargs) -> Dict[str, Any]:
    """
    Module-level wrapper for LiquidityAnalyzer.detect_liquidity_sweeps.

    Keeps backward compatibility with function-style usage. Returns detailed dict
    describing buy/sell sweep detections and numeric details useful for
    downstream decision-making.
    """
    la = LiquidityAnalyzer()
    return la.detect_liquidity_sweeps(df, **kwargs)


def detect_internal_external_liquidity(df: pd.DataFrame, **kwargs) -> Dict[str, bool]:
    """Wrapper for internal/external liquidity detection."""
    la = LiquidityAnalyzer()
    return la.detect_internal_external_liquidity(df, **kwargs)


def detect_kill_zone(now_dt: datetime, **kwargs) -> bool:
    """Wrapper for detect_kill_zone; accepts datetime object and optional sessions."""
    la = LiquidityAnalyzer()
    return la.detect_kill_zone(now_dt, **kwargs)


def detect_acc_dist(df: pd.DataFrame, **kwargs) -> Dict[str, bool]:
    """Wrapper for accumulation/distribution detection."""
    la = LiquidityAnalyzer()
    return la.detect_acc_dist(df, **kwargs)


def detect_imbalance_zones(df: pd.DataFrame, **kwargs) -> List[Dict[str, Any]]:
    """Wrapper for imbalance zones detection. Returns list of zones sorted by imbalance score."""
    la = LiquidityAnalyzer()
    return la.detect_imbalance_zones(df, **kwargs)


def detect_premium_discount_zones(df: pd.DataFrame, **kwargs) -> Dict[str, float]:
    """Wrapper for premium/discount band calculation."""
    la = LiquidityAnalyzer()
    return la.detect_premium_discount_zones(df, **kwargs)


def detect_volatility_regime(df: pd.DataFrame, **kwargs) -> Dict[str, Any]:
    """Wrapper for volatility regime classification."""
    la = LiquidityAnalyzer()
    return la.detect_volatility_regime(df, **kwargs)


def detect_liquidity_pools_map(df: pd.DataFrame, **kwargs) -> Dict[str, Any]:
    """Wrapper for liquidity pools heatmap generation."""
    la = LiquidityAnalyzer()
    return la.detect_liquidity_pools_map(df, **kwargs)


def detect_liquidity_pressure(df: pd.DataFrame, **kwargs) -> Dict[str, Any]:
    """Wrapper for directional liquidity pressure approximation."""
    la = LiquidityAnalyzer()
    return la.detect_liquidity_pressure(df, **kwargs)


def detect_order_flow_shift(df: pd.DataFrame, **kwargs) -> Dict[str, Any]:
    """Wrapper for order flow shift detection."""
    la = LiquidityAnalyzer()
    return la.detect_order_flow_shift(df, **kwargs)


def detect_liquidity_engine_snapshot(df: pd.DataFrame, **kwargs) -> Dict[str, Any]:
    """Wrapper returning consolidated liquidity snapshot (all major liquidity signals)."""
    la = LiquidityAnalyzer()
    return la.detect_liquidity_engine_snapshot(df, **kwargs)


# -------------------- Example usage (script mode) ----------------
if __name__ == "__main__":
    # Quick demo producing synthetic data to show usage
    import matplotlib.pyplot as plt

    print("LIQUIDITY.py - demo run\n")
    N = 300
    rng = np.cumsum(np.random.randn(N)) + 1000.0
    df = pd.DataFrame({
        'time': pd.date_range(end=pd.Timestamp.utcnow(), periods=N, freq='T'),
        'open': rng + np.random.randn(N) * 0.5,
        'high': rng + np.abs(np.random.randn(N) * 1.0) + 0.5,
        'low': rng - np.abs(np.random.randn(N) * 1.0) - 0.5,
        'close': rng + np.random.randn(N) * 0.6,
        'tick_volume': np.random.randint(50, 500, size=N),
        'spread': np.random.uniform(0.1, 1.0, size=N)
    })

    la = LiquidityAnalyzer(default_lookback=60)
    snap = la.detect_liquidity_engine_snapshot(df, lookback=80)

    print("Snapshot keys:", list(snap.keys()))
    print("\nSweep summary:", snap['sweep'])
    print("\nPremium/Discount:", snap['premium_discount'])
    print("\nTop liquidity pools:", snap['pools_top_zones'])
    print("\nImbalance zones (top):", snap['imbalance_zones'])
    print("\nVolatility regime:", snap['volatility'])
    print("\nLiquidity pressure:", snap['pressure'])
    print("\nOrder flow shift:", snap['order_flow_shift'])

    # Quick plot of liquidity pool volumes (optional)
    pools = la.detect_liquidity_pools_map(df, lookback=80, bins=60)
    if pools:
        edges = pools['bins']
        vols = pools['volumes']
        centers = (edges[:-1] + edges[1:]) / 2
        plt.figure(figsize=(8,4))
        plt.bar(centers, vols, width=(edges[1]-edges[0]))
        plt.title('Liquidity pools heatmap (volume by price bin)')
        plt.xlabel('Price'); plt.ylabel('Volume')
        plt.tight_layout(); plt.show()

    print('\nDemo complete.')
