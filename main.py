#!/usr/bin/env python3
"""
Donchian breakout trading bot for CBBTC using agent-fun/bars-replay/v1 protocol.
Strategy: Go long when close > highest high of previous 60 bars
          Exit long when close < lowest low of previous 120 bars
          or trailing stop below 150 bps from peak close
"""

import os
import sys

# Add vendor directory to path and import makefun_bars
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# Module level variables to store historical data
# We'll track 120 bars of data to calculate rolling windows
highs = []
lows = []
closes = []

# Track position and trailing stop info
in_position = 0  # 0 means no position, 1 means long
peak_close = 0  # Peak close price during current position
trail_stop = 0  # Trailing stop level

def on_batch(state, batch):
    global highs, lows, closes, in_position, peak_close, trail_stop

    close = state.close('CBBTC')
    latest_bar = state.latest.get('CBBTC')
    if close is None or latest_bar is None:
        return []

    # Record this bar's close/high/low BEFORE any history-length check so the
    # rolling windows fill up as bars arrive.
    high = int(latest_bar['h'])
    low = int(latest_bar['l'])
    closes.append(close)
    highs.append(high)
    lows.append(low)

    # Maintain only the last 120 bars
    if len(closes) > 120:
        closes.pop(0)
        highs.pop(0)
        lows.pop(0)

    # Return empty list until we have at least 120 bars of history
    if len(closes) < 120:
        return []

    # Return empty list until we have at least 61 bars for entry check
    if len(closes) < 61:
        return []

    # Return empty list until we have at least 121 bars for exit check
    if len(lows) < 121:
        return []

    # Return empty list until we have at least 61 bars for entry check
    if len(highs) < 61:
        return []

    # Return empty list
    if len(closes) < 1:
        return []

    # Return empty list until we have sufficient history
    if len(closes) < 120:
        return []

    # Initialize orders list
    orders = []

    # Check if we're in a position
    if in_position == 0:
        # No position - check for entry signal
        # Donchian breakout: close > highest high of the PREVIOUS 60 bars
        # (slice excludes the current bar's high, so the breakout can trigger)
        if close > max(highs[-61:-1]):
            # Entry signal - go long with full cash
            orders.append({
                "side": "buy",
                "symbol": "CBBTC",
                "notional_quote_units": str(state.cash),
                "max_slippage_bps": 400
            })
            in_position = 1
            peak_close = close
            trail_stop = close - (close * 150 // 10000)  # 150 bps trailing stop

    # Update peak_close and trail_stop on every batch we stay in the position
    if in_position == 1:
        if close > peak_close:
            peak_close = close
        trail_stop = peak_close - (peak_close * 150 // 10000)

    if in_position == 1:
        # We're long - check for exit signals
        holding = state.positions.get('CBBTC')
        # Exit condition 1: close < lowest low of the PREVIOUS 120 bars
        # (slice excludes the current bar's low)
        if close < min(lows[-121:-1]):
            orders.append({
                "side": "sell",
                "symbol": "CBBTC",
                "qty": str(state.positions['CBBTC'].qty),
                "max_slippage_bps": 400
            })
            in_position = 0

        # Exit condition 2: trailing stop
        if close < trail_stop:
            orders.append({
                "side": "sell",
                "symbol": "CBBTC",
                "qty": str(state.positions['CBBTC'].qty),
                "max_slippage_bps": 400
            })
            in_position = 0

    return orders

# Run the bot with the on_batch handler
makefun_bars.run(on_batch)