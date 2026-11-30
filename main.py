#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "vendor"))
import makefun_bars

# Module-level globals
highs = []
lows = []
closes = []

holding_pos = 0
peak_close = 0
trail_stop = 0
SYMBOL = "CBBTC"


def on_batch(state, batch):
    global highs, lows, closes, holding_pos, peak_close, trail_stop

    close = state.close(SYMBOL)
    latest_bar = state.latest.get(SYMBOL)
    if close is None or latest_bar is None:
        return []

    # Record this bar's close/high/low BEFORE any length check so the
    # rolling windows fill up as bars arrive.
    high = int(latest_bar["h"])
    low = int(latest_bar["l"])
    closes.append(close)
    highs.append(high)
    lows.append(low)

    # Trim lists to the last 120 bars
    if len(closes) > 120:
        closes.pop(0)
        highs.pop(0)
        lows.pop(0)

    # Return empty list until we have at least 120 bars of history
    if len(closes) < 120:
        return []

    # Initialize orders list
    orders = []

    # Check if we're in a position
    if holding_pos == 0:
        # No position - check for entry signal
        # Donchian breakout: close > highest high of the PREVIOUS 60 bars
        # (slice excludes the current bar's high, so the breakout can trigger)
        if close > max(highs[-61:-1]):
            # Entry signal - go long with full cash
            orders.append({
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": str(state.cash),
                "max_slippage_bps": 400
            })
            holding_pos = 1
            peak_close = close
            trail_stop = close - close * 150 // 10000  # 150 bps trailing stop

    # While in position - check exit signals and update trailing stop
    if holding_pos == 1:
        # Exit condition: close < lowest low of the PREVIOUS 120 bars
        # (slice excludes the current bar's low)
        if close < min(lows[-121:-1]):
            orders.append({
                "side": "sell",
                "symbol": SYMBOL,
                "qty": str(state.positions["CBBTC"].qty),
                "max_slippage_bps": 400
            })
            holding_pos = 0
        else:
            # Update peak_close and trail_stop on every batch while in position
            if close > peak_close:
                peak_close = close
            trail_stop = peak_close - peak_close * 150 // 10000

    return orders


# Run the bot with the on_batch handler
makefun_bars.run(on_batch)