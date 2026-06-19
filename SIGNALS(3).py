"""
SIGNALS.py — Smart Signal Engine

Class-based module collecting signal-generation logic for SMC + liquidity-aware
algorithmic trading. Works hand-in-hand with LIQUIDITY.py (use liquidity snapshots
as context for stronger signal decisions).

Design goals
------------
- Combine classic price-action rules (MSS, BOS, FVG, Engulfing) with advanced
  structural features (DMR, RVI, HTF-LTF alignment) and liquidity fusion.
- Provide deterministic, explainable outputs with a confidence score and
  reasons list for easy auditing and backtesting.
- Expose `SignalEngine` class and function-level wrappers for backwards
  compatibility.

Expected input: DataFrame with columns ['time','open','high','low','close','tick_volume','spread']

Primary outputs (dict):
    {
      'signal_type': 'BUY'|'SELL'|'NONE'|'AI_CONFIRMED_BUY'|'AI_CONFIRMED_SELL',
      'direction': 'BUY'|'SELL'|'NEUTRAL',
      'confidence': float(0.0-1.0),
      'reasons': [list of short reason codes],
      'timestamp': last candle time,
      'context': { ... }  # structural & liquidity context
    }

This module contains:
- SignalEngine (class)
    - detect_mss
    - detect_bos
    - detect_fvg / detect_ifvg
    - detect_bpr (overlapping FVG clusters)
    - detect_bullish_engulfing
    - detect_cisd
    - detect_swings
    - displacement_momentum_ratio (DMR)
    - reaction_velocity_index (RVI)
    - structural_fractal_alignment (SFA)
    - reversal_confluence_matrix (RCM)
    - ai_fusion_hook (placeholder for AI model integration)
    - generate_signal (main method)

- Module-level wrappers for convenience

Extensive docstrings accompany each method describing heuristics and outputs.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Optional, Dict, Any, List, Tuple

# -------------------------- Utilities ----------------------------

def _ensure_length(df: pd.DataFrame, n: int) -> bool:
    return df is not None and len(df) >= n

# small numeric safe helpers
def _safe_div(a: float, b: float) -> float:
    return a / b if b != 0 else 0.0

# -------------------------- Signal Engine ------------------------

class SignalEngine:
    """SignalEngine generates trading signals combining price-action,
    structure detection, and liquidity context.

    Parameters
    ----------
    default_lookback : int
        Default lookback used for various detectors; tuned for LTF by default
        but can be increased for HTF bias.
    htfl_alignment_window : int
        Window used to compare HTF vs LTF fractal alignment (used in SFA).
    """

    def __init__(self, default_lookback: int = 50, htfl_alignment_window: int = 4):
        self.default_lookback = default_lookback
        self.htfl_alignment_window = htfl_alignment_window

    # ------------------ Basic price-action detectors ----------------
    def detect_swings(self, df: pd.DataFrame, left: int = 3, right: int = 3) -> Tuple[List[int], List[int]]:
        """
        Detect simple zig-zag swing highs and lows.

        Returns
        -------
        swing_highs, swing_lows : lists of indices
        """
        highs = df['high'].values
        lows = df['low'].values
        n = len(df)
        swing_highs = []
        swing_lows = []
        for i in range(left, n - right):
            is_high = True
            is_low = True
            for j in range(i - left, i + right + 1):
                if highs[i] < highs[j]:
                    is_high = False
                if lows[i] > lows[j]:
                    is_low = False
            if is_high:
                swing_highs.append(i)
            if is_low:
                swing_lows.append(i)
        return swing_highs, swing_lows

    def detect_mss(self, df: pd.DataFrame, lookback: int = 5) -> Optional[str]:
        """
        Market Structure Shift (MSS) simplified.
        - If last close breaks above recent swing high -> BUY
        - If last close breaks below recent swing low -> SELL
        Returns 'BUY'/'SELL'/None
        """
        if not _ensure_length(df, lookback + 3):
            return None
        highs = df['high'].iloc[-(lookback+1):-1]
        lows = df['low'].iloc[-(lookback+1):-1]
        last_high = highs.max()
        last_low = lows.min()
        last_close = df['close'].iloc[-1]
        prev_close = df['close'].iloc[-2]
        if last_close > last_high and prev_close <= last_high:
            return 'BUY'
        if last_close < last_low and prev_close >= last_low:
            return 'SELL'
        return None

    def detect_bos(self, df: pd.DataFrame, lookback: int = 50) -> Optional[str]:
        """
        Break of Structure (BOS) simplified.
        - If latest high > prior lookback high -> BOS_UP
        - If latest low < prior lookback low -> BOS_DOWN
        Returns 'BOS_UP'/'BOS_DOWN'/None
        """
        if not _ensure_length(df, lookback + 2):
            return None
        prior_high = df['high'].iloc[-(lookback+1):-1].max()
        prior_low = df['low'].iloc[-(lookback+1):-1].min()
        last_high = df['high'].iloc[-1]
        last_low = df['low'].iloc[-1]
        if last_high > prior_high:
            return 'BOS_UP'
        if last_low < prior_low:
            return 'BOS_DOWN'
        return None

    # ------------------ Candlestick / Pattern detectors ---------------
    def detect_bullish_engulfing(self, df: pd.DataFrame) -> Optional[str]:
        """
        Check last two closed candles for bullish or bearish engulfing.
        Returns 'BULL'/'BEAR'/None
        """
        if not _ensure_length(df, 4):
            return None
        prev = df.iloc[-3]
        last = df.iloc[-2]
        a_open, a_close = prev['open'], prev['close']
        b_open, b_close = last['open'], last['close']
        # bullish engulf
        if (b_close > b_open) and (b_close >= a_open) and (b_open <= a_close):
            return 'BULL'
        # bearish engulf
        if (b_close < b_open) and (b_close <= a_open) and (b_open >= a_close):
            return 'BEAR'
        return None

    def detect_cisd(self, df: pd.DataFrame, n: int = 2) -> Optional[str]:
        """
        Consecutive in same direction (CISD): detect if last n candles closed same direction.
        Returns 'BULL'/'BEAR'/None
        """
        if not _ensure_length(df, n + 2):
            return None
        # use last n completed candles
        closes = df['close'].iloc[-n-1:-1].values
        opens = df['open'].iloc[-n-1:-1].values
        ups = all(closes[i] > opens[i] for i in range(len(closes)))
        downs = all(closes[i] < opens[i] for i in range(len(closes)))
        if ups:
            return 'BULL'
        if downs:
            return 'BEAR'
        return None

    # ------------------ FVG & iFVG & BPR ----------------
    def detect_fvg(self, df: pd.DataFrame, candles_back: int = 3, min_gap_points: float = 0.0) -> bool:
        """
        Simple 3-candle FVG detection. Returns True if last candle 'fills' a body-gap
        between candles a and b (older->newer) and we've closed into that gap.
        This function returns True when an FVG was present and has been interacted with.
        """
        if not _ensure_length(df, candles_back + 1):
            return False
        a = df.iloc[-(candles_back+1)]
        b = df.iloc[-candles_back]
        c = df.iloc[-1]
        a_body_high = max(a['open'], a['close'])
        a_body_low = min(a['open'], a['close'])
        b_body_high = max(b['open'], b['close'])
        b_body_low = min(b['open'], b['close'])
        bullish_fvg = a_body_high < b_body_low and (b_body_low - a_body_high) > min_gap_points
        bearish_fvg = a_body_low > b_body_high and (a_body_low - b_body_high) > min_gap_points
        if bullish_fvg and c['close'] > a_body_high:
            return True
        if bearish_fvg and c['close'] < a_body_low:
            return True
        return False

    def detect_ifvg(self, df: pd.DataFrame, lookback: int = 10) -> bool:
        """
        Internal FVG: detect small internal gaps in recent window and check if last close cleared them.
        Returns True if an internal gap existed and was cleared.
        """
        if not _ensure_length(df, lookback + 2):
            return False
        for i in range(2, lookback):
            a = df.iloc[-(i+2)]
            b = df.iloc[-(i+1)]
            a_high = max(a['open'], a['close'])
            a_low = min(a['open'], a['close'])
            b_high = max(b['open'], b['close'])
            b_low = min(b['open'], b['close'])
            if a_high < b_low and df['close'].iloc[-1] > a_high:
                return True
            if a_low > b_high and df['close'].iloc[-1] < a_low:
                return True
        return False

    def detect_bpr(self, df: pd.DataFrame, window: int = 8) -> bool:
        """
        BPR (clustered FVGs): look for overlapping FVG ranges in recent window.
        Returns True if overlapping ranges found.
        """
        if not _ensure_length(df, window + 3):
            return False
        fvg_ranges: List[Tuple[float, float]] = []
        for i in range(3, window+3):
            a = df.iloc[-(i+2)]
            b = df.iloc[-(i+1)]
            a_high = max(a['open'], a['close'])
            a_low = min(a['open'], a['close'])
            b_high = max(b['open'], b['close'])
            b_low = min(b['open'], b['close'])
            if a_high < b_low:
                fvg_ranges.append((a_high, b_low))
            if a_low > b_high:
                fvg_ranges.append((b_high, a_low))
        for i in range(len(fvg_ranges)):
            for j in range(i+1, len(fvg_ranges)):
                r1 = fvg_ranges[i]
                r2 = fvg_ranges[j]
                low = max(r1[0], r2[0])
                high = min(r1[1], r2[1])
                if low < high:
                    return True
        return False

    # ------------------ Advanced structural metrics ----------------
    def displacement_momentum_ratio(self, df: pd.DataFrame, impulsive_candles: int = 3) -> float:
        """
        DMR: ratio of impulse range to average retracement. High DMR indicates strong institutional displacement.
        Returns float >0. Higher values -> stronger impulse.
        """
        if not _ensure_length(df, impulsive_candles + 5):
            return 0.0
        recent = df.iloc[-(impulsive_candles+1):-1]
        impulse = float((recent['high'] - recent['low']).max())
        retrace = float((recent['high'] - recent['low']).mean())
        return _safe_div(impulse, retrace) if retrace > 0 else 0.0

    def reaction_velocity_index(self, df: pd.DataFrame, lookback: int = 10) -> float:
        """
        RVI: measures speed of price recovery after a sweep or impulse. Calculated as
        ratio of immediate post-impulse displacement to time (candles) taken to recover.
        Higher RVI -> faster institutional reaction.
        """
        if not _ensure_length(df, lookback + 5):
            return 0.0
        # naive: find largest wick length in lookback, measure how many candles to recover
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
        # measure recovery: from wick extreme to first candle that closes back inside body
        for j in range(max_idx+1, len(window)):
            if window.loc[j, 'close'] > window.loc[j, 'open']:
                recovery_time = j - max_idx
                return max_wick / recovery_time if recovery_time > 0 else max_wick
        return max_wick / len(window)

    def structural_fractal_alignment(self, df: pd.DataFrame, htfs: List[pd.DataFrame]) -> float:
        """
        Structural Fractal Alignment (SFA): compute alignment score between current LTF structure
        and provided HTF dataframes (htfs list). Returns a normalized score 0-1 where higher
        indicates stronger alignment across frames.

        HTF inputs are expected as list of DataFrames at higher timeframes aligned to same end time.
        For simplicity this function uses swing counts and BOS direction matching.
        """
        if not htfs:
            return 0.0
        score = 0.0
        # compute LTF BOS
        ltf_bos = self.detect_bos(df, lookback=min(self.default_lookback, len(df)//2))
        for hdf in htfs:
            try:
                he_bos = self.detect_bos(hdf, lookback=min(self.default_lookback, len(hdf)//2))
                if he_bos == ltf_bos and he_bos is not None:
                    score += 1.0
            except Exception:
                continue
        return _safe_div(score, len(htfs))

    # ------------------ Reversal Confluence Matrix (RCM) ----------------
    def reversal_confluence_matrix(self, df: pd.DataFrame, liquidity_snapshot: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Build a confluence matrix combining multiple independent signals indicating reversal potential.

        Factors included (examples):
          - CHoCH (change of character) approx via MSS
          - OB / imbalance presence (from liquidity_snapshot)
          - FVG / IFVG presence
          - RVI / DMR scores
          - RSI divergence placeholder (not implemented here)

        Returns
        -------
        dict containing:
          - score (0-100)
          - components: dict of component scores
          - decision_hint: 'REVERSAL_LIKELY'|'WEAK'|'NONE'
        """
        comp = {}
        score = 0.0
        # MSS -> CHoCH proxy
        mss = self.detect_mss(df, lookback=5)
        comp['MSS'] = 1.0 if mss is not None else 0.0
        score += comp['MSS'] * 25
        # FVG / IFVG
        fvg = 1.0 if self.detect_fvg(df) else 0.0
        ifvg = 1.0 if self.detect_ifvg(df) else 0.0
        comp['FVG'] = fvg; comp['IFVG'] = ifvg
        score += (fvg + ifvg) * 15
        # Imbalance zones
        imb_score = 0.0
        if liquidity_snapshot is not None:
            imb_z = liquidity_snapshot.get('imbalance_zones', [])
            imb_score = min(1.0, len(imb_z) / 3.0)
        comp['IMB'] = imb_score
        score += imb_score * 15
        # RVI/DMR
        rvi = self.reaction_velocity_index(df)
        dmr = self.displacement_momentum_ratio(df)
        comp['RVI'] = min(1.0, rvi / (rvi + 1))
        comp['DMR'] = min(1.0, dmr / (dmr + 1))
        score += (comp['RVI'] + comp['DMR']) * 20
        # liquidity pressure
        pressure = 0.0
        if liquidity_snapshot is not None:
            pressure = abs(liquidity_snapshot.get('pressure', {}).get('pressure', 0.0))
        comp['PRESSURE'] = pressure
        score += pressure * 10

        # Normalize to 0-100
        final = max(0.0, min(100.0, score))
        hint = 'NONE'
        if final >= 65:
            hint = 'REVERSAL_LIKELY'
        elif final >= 40:
            hint = 'WEAK'
        return {'score': final, 'components': comp, 'decision_hint': hint}

    # ------------------ AI fusion hook (placeholder) ----------------
    def ai_fusion_hook(self, df: pd.DataFrame, features: Dict[str, Any], ai_model: Optional[Any] = None) -> Dict[str, Any]:
        """
        Placeholder to integrate an ML model. Returns a dict with keys:
         - ai_signal: 0/1 or 'BUY'/'SELL'
         - ai_confidence: 0..1

        If ai_model is None this returns a neutral placeholder.
        """
        if ai_model is None:
            return {'ai_signal': None, 'ai_confidence': 0.0}
        # Example contract: ai_model.predict_proba(X) or ai_model.predict(X)
        # Caller should prepare X (features) appropriately before calling.
        try:
            pred = ai_model.predict(features)
            prob = None
            if hasattr(ai_model, 'predict_proba'):
                prob = ai_model.predict_proba(features)
            return {'ai_signal': pred, 'ai_confidence': float(prob.max()) if prob is not None else 0.5}
        except Exception:
            return {'ai_signal': None, 'ai_confidence': 0.0}

    # ------------------ Main generator ----------------
    def generate_signal(self, df: pd.DataFrame, liquidity_snapshot: Optional[Dict[str, Any]] = None,
                        ai_model: Optional[Any] = None, min_confidence: float = 0.5) -> Dict[str, Any]:
        """
        Generate a fused trading signal using rules + liquidity context + optional AI.

        Returns
        -------
        dict:
          {
            'signal_type', 'direction', 'confidence', 'reasons', 'timestamp', 'context'
          }

        Logic (high level):
        - Gather base signals: MSS, BOS, FVG, IFVG, BPR, engulfing, CISD
        - Gather structural metrics: DMR, RVI
        - Combine using a simple weighted heuristic + RCM score
        - If ai_model provided, require AI confirmation for stronger classification
        - Return 'BUY'/'SELL' with confidence 0..1 or 'NONE'
        """
        out = {
            'signal_type': 'NONE',
            'direction': 'NEUTRAL',
            'confidence': 0.0,
            'reasons': [],
            'timestamp': None,
            'context': {}
        }
        if not _ensure_length(df, 30):
            return out

        last_time = df['time'].iloc[-1] if 'time' in df.columns else None
        out['timestamp'] = last_time
        # base detectors
        mss = self.detect_mss(df)
        bos = self.detect_bos(df)
        fvg = self.detect_fvg(df)
        ifvg = self.detect_ifvg(df)
        bpr = self.detect_bpr(df)
        eng = self.detect_bullish_engulfing(df)
        cisd = self.detect_cisd(df)
        dmr = self.displacement_momentum_ratio(df)
        rvi = self.reaction_velocity_index(df)

        # assemble context
        out['context'] = {
            'mss': mss, 'bos': bos, 'fvg': fvg, 'ifvg': ifvg, 'bpr': bpr,
            'engulf': eng, 'cisd': cisd, 'dmr': dmr, 'rvi': rvi,
            'liquidity_snapshot': liquidity_snapshot
        }

        # simple scoring
        score = 0.0
        reasons: List[str] = []

        # MSS strong starter
        if mss == 'BUY':
            score += 20; reasons.append('MSS')
        if mss == 'SELL':
            score += 20; reasons.append('MSS')
        # liquidity confirmations
        if liquidity_snapshot is not None:
            sweep = liquidity_snapshot.get('sweep', {})
            pressure = liquidity_snapshot.get('pressure', {}).get('pressure', 0.0)
            if sweep.get('BUY'):
                score += 15; reasons.append('LIQ_SWP_BUY')
            if sweep.get('SELL'):
                score += 15; reasons.append('LIQ_SWP_SELL')
            # pressure adds directional bias
            score += abs(pressure) * 10
            if pressure > 0.25:
                reasons.append('BUY_PRESSURE')
            if pressure < -0.25:
                reasons.append('SELL_PRESSURE')
        # FVG/BPR/IFVG
        if fvg:
            score += 10; reasons.append('FVG')
        if ifvg:
            score += 10; reasons.append('IFVG')
        if bpr:
            score += 12; reasons.append('BPR')
        # engulfing & CISD as momentum clues
        if eng == 'BULL':
            score += 8; reasons.append('ENG_BULL')
        if eng == 'BEAR':
            score += 8; reasons.append('ENG_BEAR')
        if cisd == 'BULL':
            score += 5; reasons.append('CISD_BULL')
        if cisd == 'BEAR':
            score += 5; reasons.append('CISD_BEAR')
        # momentum metrics
        score += min(10.0, dmr * 2.0)
        score += min(10.0, rvi * 2.0)

        # BOS adds weight for continuation
        if bos == 'BOS_UP':
            score += 8; reasons.append('BOS_UP')
        if bos == 'BOS_DOWN':
            score += 8; reasons.append('BOS_DOWN')

        # RCM final aggregator
        rcm = self.reversal_confluence_matrix(df, liquidity_snapshot)
        # RCM.score (0-100) converted to 0-20 additive
        score += (rcm.get('score', 0.0) / 100.0) * 20.0
        reasons.append('RCM')

        # normalize score to 0-100 then to confidence 0..1
        score = max(0.0, min(100.0, score))
        confidence = score / 100.0

        # directional decision: prefer MSS direction, else pressure, else BOS
        direction = 'NEUTRAL'
        if mss == 'BUY' or (liquidity_snapshot and liquidity_snapshot.get('pressure', {}).get('pressure', 0) > 0.25):
            direction = 'BUY'
        elif mss == 'SELL' or (liquidity_snapshot and liquidity_snapshot.get('pressure', {}).get('pressure', 0) < -0.25):
            direction = 'SELL'
        # BOS overrides only when MSS and pressure produced no clear direction
        if direction == 'NEUTRAL':
            if bos == 'BOS_UP':
                direction = 'BUY'
            elif bos == 'BOS_DOWN':
                direction = 'SELL'

        out['confidence'] = float(confidence)
        out['reasons'] = reasons
        out['direction'] = direction

        # AI fusion optional: require AI confirmation for high-confidence classification
        ai_res = self.ai_fusion_hook(df, features=out['context'], ai_model=ai_model)
        ai_signal = ai_res.get('ai_signal')
        ai_conf = ai_res.get('ai_confidence', 0.0)
        if ai_signal is not None and ai_conf > 0.6:
            # if AI agrees with direction, boost confidence
            if (ai_signal == 1 and direction == 'BUY') or (ai_signal == 0 and direction == 'SELL'):
                out['confidence'] = min(1.0, out['confidence'] + ai_conf * 0.2)
                out['signal_type'] = 'AI_CONFIRMED_' + direction
            else:
                # conflict: reduce confidence
                out['confidence'] = max(0.0, out['confidence'] - ai_conf * 0.3)
                out['signal_type'] = 'NONE'
        else:
            # no AI or low ai_conf
            if out['confidence'] >= min_confidence and direction in ('BUY', 'SELL'):
                out['signal_type'] = direction
            else:
                out['signal_type'] = 'NONE'

        return out


# ---------------- Module-level wrappers ----------------

def generate_signal(df: pd.DataFrame, liquidity_snapshot: Optional[Dict[str, Any]] = None,
                    ai_model: Optional[Any] = None, **kwargs) -> Dict[str, Any]:
    """Convenience wrapper using default SignalEngine instance."""
    se = SignalEngine()
    return se.generate_signal(df, liquidity_snapshot=liquidity_snapshot, ai_model=ai_model, **kwargs)

# ---------------- Example usage ----------------
if __name__ == '__main__':
    # quick synthetic demo
    N = 400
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

    # create liquidity snapshot from LIQUIDITY analyzer (simple integration demo)
    from LIQUIDITY import LiquidityAnalyzer
    la = LiquidityAnalyzer(default_lookback=60)
    snap = la.detect_liquidity_engine_snapshot(df, lookback=80)

    se = SignalEngine(default_lookback=60)
    sig = se.generate_signal(df, liquidity_snapshot=snap)
    print("Signal:", sig)
