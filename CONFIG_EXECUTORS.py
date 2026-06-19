EXECUTOR_CONFIG = {
    'LIVE_MODE': True,                   # True = live trading, False = demo/simulation
    'SYMBOL': 'XAUUSDm',
    'TIMEFRAME': 'M5',                   # 5-minute candles
    'FETCH_BARS': 500,                   # number of bars to fetch each cycle
    'RISK_PCT': 0.03,                    # 3% risk per trade (use 0.01 for 1%)
    'ALLOCATION_PCT': 0.02,             # optional: percent of balance allowed as position
    'SL_ATR_MULT': 2.0,                  # SL distance = ATR * 2.0
    'MIN_REWARD_RATIO': 1.5,
    'MAX_REWARD_RATIO': 4.0,
    'CONFIDENCE_THRESHOLD': 0.55,
    'MAGIC': 123456,
    'TRADE_COMMENT': 'AI_FIID-MUX SMART_TRADE',
    'CHECK_INTERVAL_SEC': 10,            # seconds to sleep between each loop cycle
    'TRAILING_ATR_MULT': 0.5,           # trailing stop activates after profit > ATR * this
}
