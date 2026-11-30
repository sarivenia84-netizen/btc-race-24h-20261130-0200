#!/usr/bin/env python3
"""Donchian breakout bot for make.fun btc-race-24h (agent-fun/bars-replay/v1).

Strategy (single asset, long only, cash earns nothing):
- Enter long when the latest close breaks above the highest high of the
  previous ENTRY_LOOKBACK bars (a Donchian upside breakout).
- Exit when the latest close breaks below the lowest low of the previous
  EXIT_LOOKBACK bars, or when a trailing stop from the position's peak close
  is hit (whichever comes first).
- Goes all-in (fraction of cash) on entry and flat on exit; never resizes.

Deterministic: pure function of the bars seen so far; no clock, no random,
no network. Orders are market orders with a generous slippage cap.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
ENTRY_LOOKBACK = 60    # breakout window (bars)
EXIT_LOOKBACK = 120    # breakdown window (bars)
TRAIL_STOP_BPS = 150   # trailing stop from peak close while holding
BUY_FRACTION = 1.0     # fraction of cash deployed on entry
MAX_SLIPPAGE_BPS = 400 # generous: bound on adverse move incl. impact

highs = []
lows = []


def on_batch(state, batch):
    close = state.close(SYMBOL)
    if close is None:
        return []
    highs.append(int(state.latest[SYMBOL]["h"]))
    lows.append(int(state.latest[SYMBOL]["l"]))
    k = len(highs) - 1
    need = max(ENTRY_LOOKBACK, EXIT_LOOKBACK)
    if k < need:
        return []

    pos = state.positions.get(SYMBOL)
    if pos is not None:
        # update trailing peak with this close
        on_batch.peak = max(on_batch.peak, close)
        stop = on_batch.peak * (10000 - TRAIL_STOP_BPS) // 10000
        breakdown = close < min(lows[k - EXIT_LOOKBACK + 1: k + 1])
        if breakdown or close <= stop:
            return [{"side": "sell", "symbol": SYMBOL, "qty": str(pos.qty),
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []
    else:
        breakout = close > max(highs[k - ENTRY_LOOKBACK: k])
        if breakout:
            notional = int(state.cash * BUY_FRACTION)
            if notional > int(state.hello["fees"]["min_notional_quote_units"]):
                on_batch.peak = close
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": str(notional),
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []


on_batch.peak = 0

makefun_bars.run(on_batch)
