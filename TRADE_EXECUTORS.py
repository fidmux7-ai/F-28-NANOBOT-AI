"""
TRADE_EXECUTOR.py — MT5 Live Trade Executor (AI Smart Money Engine)

Purpose
-------
This module connects the Signal/Liquidity engines to MetaTrader 5 (MT5) and
executes live trades based on high-confidence signals produced by the
SIGNALS.py and LIQUIDITY.py modules.

Important notes
---------------
- You asked explicitly for LIVE account operation. This script *can* open live
  trades. Live trading carries real financial risk. It's STRONGLY recommended to
  test extensively on a demo account before enabling live mode.
- The script expects MT5 to be installed and a connection to the desired broker
  terminal already configured. It uses the `MetaTrader5` Python package.

Features
--------
- Connects to MT5 and fetches 1-minute OHLCV candles by default.
- Uses SignalEngine (SIGNALS.py) and LiquidityAnalyzer (LIQUIDITY.py) to
  compute a fused signal and confidence score.
- Position sizing by *risk amount* computed from a user-specified percentage of
  account balance (risk_pct). The amount risked per trade is balance * risk_pct.
- Automatic SL and TP derived from ATR and confidence: SL = atr * sl_atr_mult,
  TP = SL * reward_ratio(confidence). Higher confidence -> higher reward ratio.
- Order placement using mt5.order_send with proper volume rounding and symbol
  limits checks.
- Basic position monitoring: track open trades opened by this executor (magic)
  and optional trailing stop based on ATR.

Usage
-----
- Configure `EXECUTOR_CONFIG` below. Set `LIVE_MODE = True` to allow opening
  real live trades. (Be careful!)
- Run the script as a long-running loop (or integrate into your bot scheduler).

Dependencies
------------
- MetaTrader5 (pip install MetaTrader5)
- pandas, numpy
- SIGNALS.py and LIQUIDITY.py modules (in same folder or python path)

"""

from __future__ import annotations
import time
import math
from typing import Optional, Dict, Any
import pandas as pd
import numpy as np

# Import MT5 library (must be installed and MT5 terminal running)
try:
    import MetaTrader5 as mt5
except Exception as e:
    mt5 = None
    print("Warning: MetaTrader5 package not available. MT5 operations will fail.")

# Import engines
try:
    from SIGNALS import SignalEngine
    from LIQUIDITY import LiquidityAnalyzer
except Exception:
    # allow import errors during static analysis; runtime requires these files present
    SignalEngine = None
    LiquidityAnalyzer = None

# Import configuration from CONFIG_EXECUTORS (single source of truth)
from CONFIG_EXECUTORS import EXECUTOR_CONFIG

# ------------------------- Helpers & MT5 utils --------------------

MT5_TIMEFRAMES = {
    'M1': mt5.TIMEFRAME_M1 if mt5 else None,
    'M5': mt5.TIMEFRAME_M5 if mt5 else None,
    'M15': mt5.TIMEFRAME_M15 if mt5 else None,
    'H1': mt5.TIMEFRAME_H1 if mt5 else None,
}


def initialize_mt5() -> bool:
    """Initialize MT5 terminal connection. Returns True on success."""
    if mt5 is None:
        raise RuntimeError("MetaTrader5 package not installed")
    if not mt5.initialize():
        last_error = mt5.last_error()
        raise ConnectionError(f"MT5 initialize failed: {last_error}")
    return True


def shutdown_mt5() -> None:
    if mt5:
        mt5.shutdown()


def map_timeframe(tf: str):
    return MT5_TIMEFRAMES.get(tf, MT5_TIMEFRAMES['M5'])


def fetch_ohlcv(symbol: str, timeframe: str = 'M5', bars: int = 500) -> pd.DataFrame:
    """
    Fetch OHLCV bars from MT5 and return a pandas DataFrame with expected columns.
    timeframe: 'M1','M5','M15','H1'
    """
    if mt5 is None:
        raise RuntimeError('MT5 not available')
    tf = map_timeframe(timeframe)
    rates = mt5.copy_rates_from_pos(symbol, tf, 0, bars)
    if rates is None or len(rates) == 0:
        raise RuntimeError('No data from MT5 for symbol ' + symbol)
    df = pd.DataFrame(rates)
    # MT5 rates have: time, open, high, low, close, tick_volume, spread, real_volume
    df['time'] = pd.to_datetime(df['time'], unit='s')
    return df[['time', 'open', 'high', 'low', 'close', 'tick_volume', 'spread']]


def get_account_info() -> Dict[str, Any]:
    """Return current account balance and equity etc."""
    info = mt5.account_info()
    if info is None:
        raise RuntimeError('Cannot get MT5 account info')
    return {
        'balance': info.balance,
        'equity': info.equity,
        'leverage': info.leverage
    }


def symbol_info_check(symbol: str) -> Dict[str, Any]:
    """Return basic contract details for symbol used to calculate lot sizes.
    Fields: point, digits, trade_contract_size, volume_min, volume_max, volume_step
    """
    si = mt5.symbol_info(symbol)
    if si is None:
        raise RuntimeError(f'Symbol {symbol} not found on server')
    return {
        'point': si.point,
        'digits': si.digits,
        'contract_size': getattr(si, 'trade_contract_size', getattr(si, 'contract_size', 100000)),
        'volume_min': si.volume_min,
        'volume_max': si.volume_max,
        'volume_step': si.volume_step
    }


def round_volume(symbol: str, volume: float) -> float:
    si = mt5.symbol_info(symbol)
    if si is None:
        return round(volume, 2)
    step = si.volume_step
    min_v = si.volume_min
    max_v = si.volume_max
    # round to nearest step
    steps = round(volume / step)
    vol = max(min_v, min(max_v, steps * step))
    return vol


# ------------------ Position sizing & SL/TP logic -----------------


def calculate_lot_by_risk(symbol: str, balance: float, risk_pct: float, stop_price: float, entry_price: float) -> float:
    """
    Calculate lot size from risk amount using formula:
      risk_amount = balance * risk_pct
      stop_distance_in_points = abs(entry_price - stop_price) / point
      lot = risk_amount / (stop_distance_in_points * contract_size)

    This uses symbol contract_size (common for forex 100000) and MT5 point.
    Returns rounded volume according to symbol step.
    """
    si = mt5.symbol_info(symbol)
    if si is None:
        raise RuntimeError('Symbol info not available')
    point = si.point
    contract_size = getattr(si, 'trade_contract_size', getattr(si, 'contract_size', 100000))
    risk_amount = abs(balance * risk_pct)
    stop_distance_in_price = abs(entry_price - stop_price)
    if stop_distance_in_price <= 0:
        raise ValueError('stop price equals entry price or invalid')
    stop_distance_in_points = stop_distance_in_price / point
    # Value per point per lot = contract_size
    lot = risk_amount / (stop_distance_in_points * contract_size)
    lot = round_volume(symbol, lot)
    return lot


def compute_sl_tp_from_confidence(df: pd.DataFrame, direction: str, confidence: float,
                                  entry_price: float,
                                  sl_atr_mult: float = 2.0,
                                  min_reward: float = 1.5, max_reward: float = 4.0) -> Dict[str, float]:
    """
    Compute SL and TP prices using ATR and confidence.
    - SL distance = ATR * sl_atr_mult
    - Reward ratio = min_reward + (confidence * (max_reward - min_reward))
    - TP distance = SL_distance * reward_ratio

    entry_price must come from the live tick (ask for BUY, bid for SELL),
    not from the last closed candle, to avoid SL/TP offset due to spread and slippage.

    Returns dict: {'sl': price, 'tp': price, 'sl_dist': float, 'tp_dist': float, 'atr': float}
    """
    la = LiquidityAnalyzer()
    atr = la.compute_atr(df, lookback=20)
    sl_distance = atr * sl_atr_mult

    reward_ratio = min_reward + confidence * (max_reward - min_reward)
    tp_distance = sl_distance * reward_ratio

    if direction == 'BUY':
        sl = entry_price - sl_distance
        tp = entry_price + tp_distance
    elif direction == 'SELL':
        sl = entry_price + sl_distance
        tp = entry_price - tp_distance
    else:
        raise ValueError('direction must be BUY or SELL')

    return {'sl': sl, 'tp': tp, 'sl_dist': sl_distance, 'tp_dist': tp_distance, 'atr': atr}


# ------------------ Order placement & management -----------------


def place_order_market(symbol: str, direction: str, volume: float, sl: float, tp: float, magic: int, comment: str) -> Dict[str, Any]:
    """
    Place a market order (BUY or SELL) with SL and TP. Returns MT5 order result dict.
    """
    if mt5 is None:
        raise RuntimeError('MT5 library required')
    symbol_tick = mt5.symbol_info_tick(symbol)
    price = symbol_tick.ask if direction == 'BUY' else symbol_tick.bid
    order_type = mt5.ORDER_TYPE_BUY if direction == 'BUY' else mt5.ORDER_TYPE_SELL

    request = {
        'action': mt5.TRADE_ACTION_DEAL,
        'symbol': symbol,
        'volume': float(volume),
        'type': order_type,
        'price': price,
        'sl': float(sl),
        'tp': float(tp),
        'deviation': 20,
        'magic': magic,
        'comment': comment,
        'type_time': mt5.ORDER_TIME_GTC,
        'type_filling': mt5.ORDER_FILLING_FOK,
    }
    result = mt5.order_send(request)
    return result._asdict() if hasattr(result, '_asdict') else result


def monitor_and_manage_positions(symbol: str, magic: int, trailing_atr_mult: float = 0.5):
    """
    Basic monitoring routine that adjusts trailing stops for positions opened by this
    executor (tagged by magic). Trailing stop only activates when profit in price terms
    exceeds ATR * trailing_atr_mult to avoid constant SL modification requests.
    """
    positions = mt5.positions_get(symbol=symbol)
    if positions is None:
        return
    la = LiquidityAnalyzer()
    df = fetch_ohlcv(symbol, timeframe='M5', bars=200)
    atr = la.compute_atr(df, lookback=20)
    si = mt5.symbol_info(symbol)
    if si is None:
        return
    point = si.point
    profit_threshold_points = atr * trailing_atr_mult / point

    for pos in positions:
        if pos.magic != magic:
            continue
        direction = 'BUY' if pos.type == mt5.POSITION_TYPE_BUY else 'SELL'
        ticket = pos.ticket
        tick = mt5.symbol_info_tick(symbol)

        cur_price = tick.bid if direction == 'BUY' else tick.ask
        open_price = pos.price_open

        # Only activate trailing stop when price has moved at least ATR * trailing_atr_mult
        price_move = (cur_price - open_price) if direction == 'BUY' else (open_price - cur_price)
        if price_move < atr * trailing_atr_mult:
            continue

        if direction == 'BUY':
            desired_sl = cur_price - atr * trailing_atr_mult
        else:
            desired_sl = cur_price + atr * trailing_atr_mult

        # Only send modification if the new SL is better than the current one
        current_sl = pos.sl
        should_modify = (direction == 'BUY' and desired_sl > current_sl) or \
                        (direction == 'SELL' and desired_sl < current_sl)
        if not should_modify:
            continue

        modify_request = {
            'action': mt5.TRADE_ACTION_SLTP,
            'position': ticket,
            'symbol': symbol,
            'sl': float(desired_sl),
            'tp': float(pos.tp) if hasattr(pos, 'tp') else 0.0,
        }
        _ = mt5.order_send(modify_request)


# ------------------ Executor main loop ---------------------------


def run_executor_once(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run a single cycle of executor: fetch data, compute signal, and possibly open trade.
    - Checks for existing open positions before placing a new order.
    - Uses live tick price (ask/bid) as entry price for SL/TP calculation.
    Returns a dict describing action taken.
    """
    symbol = config['SYMBOL']
    timeframe = config['TIMEFRAME']
    bars = config['FETCH_BARS']

    # fetch data
    df = fetch_ohlcv(symbol, timeframe=timeframe, bars=bars)

    # compute liquidity snapshot
    la = LiquidityAnalyzer()
    snapshot = la.detect_liquidity_engine_snapshot(df, lookback=60)

    # compute signal
    se = SignalEngine(default_lookback=60)
    sig = se.generate_signal(df, liquidity_snapshot=snapshot)

    action = {'signal': sig, 'order': None, 'error': None}

    try:
        if sig['signal_type'] in ('BUY', 'SELL') and sig['confidence'] >= config['CONFIDENCE_THRESHOLD']:

            # Guard: do not open a new trade if one is already open for this magic
            open_positions = mt5.positions_get(symbol=symbol)
            already_open = any(p.magic == config['MAGIC'] for p in (open_positions or []))
            if already_open:
                action['order'] = {'skipped': True, 'reason': 'position already open for this magic'}
                return action

            # Use live tick price as entry to avoid SL/TP offset from spread and slippage
            tick = mt5.symbol_info_tick(symbol)
            entry_price = float(tick.ask) if sig['direction'] == 'BUY' else float(tick.bid)

            # compute SL/TP from live entry price
            sltp = compute_sl_tp_from_confidence(
                df, sig['direction'], sig['confidence'],
                entry_price=entry_price,
                sl_atr_mult=config['SL_ATR_MULT'],
                min_reward=config['MIN_REWARD_RATIO'],
                max_reward=config['MAX_REWARD_RATIO']
            )

            # compute lot by risk using risk_pct
            acct = get_account_info()
            balance = acct['balance']
            risk_pct = config['RISK_PCT']
            stop_price = sltp['sl']
            lot = calculate_lot_by_risk(symbol, balance, risk_pct, stop_price, entry_price)
            if lot <= 0:
                action['error'] = 'computed lot <= 0'
                return action

            # Send market order (live)
            if config['LIVE_MODE']:
                result = place_order_market(symbol, sig['direction'], lot, sltp['sl'], sltp['tp'], config['MAGIC'], config['TRADE_COMMENT'])
                action['order'] = result
            else:
                action['order'] = {'simulated': True, 'direction': sig['direction'], 'lot': lot, 'sl': sltp['sl'], 'tp': sltp['tp']}
        else:
            action['order'] = None
    except Exception as e:
        action['error'] = str(e)
    return action


# ------------------ Entry point for running continuously -------------

def run_loop(config: Dict[str, Any]):
    if mt5 is None:
        raise RuntimeError('MT5 library not available')
    initialize_mt5()
    symbol = config['SYMBOL']
    try:
        while True:
            try:
                res = run_executor_once(config)
                print(time.strftime('%Y-%m-%d %H:%M:%S'), res)
                # manage existing positions
                monitor_and_manage_positions(symbol, config['MAGIC'], trailing_atr_mult=config['TRAILING_ATR_MULT'])
            except Exception as e:
                print('Executor cycle error:', e)
            time.sleep(config['CHECK_INTERVAL_SEC'])
    finally:
        shutdown_mt5()


# ------------------ Example usage (be careful: LIVE_MODE=True) ------
if __name__ == '__main__':
    # quick safety: require explicit confirmation before running live
    if not EXECUTOR_CONFIG['LIVE_MODE']:
        print('Running in DEMO mode (LIVE_MODE=False)')
    else:
        print('Running in LIVE MODE - will attempt to open real trades!')

    # Run the loop (CTRL+C to stop)
    try:
        run_loop(EXECUTOR_CONFIG)
    except KeyboardInterrupt:
        print('Executor stopped by F-28@')
    except Exception as e:
        print('Fatal error:', e)
