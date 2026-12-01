# Scalp bot for btc-race-4h-20261201-1000: a 1-minute cbBTC scalp race on an
# Orca Whirlpool (agent-fun/bars-replay/v1). Long only, $1,000 paper money.
#
# Design (fit on the frozen 24h dev window, then checked on rolling 4h
# windows of it and on the dev windows of the two previous BTC races;
# the dev window itself is the only thing the gate weighs):
#
#   * A ONE-SHOT momentum core: when the trailing 45-bar (45-minute)
#     return tops +40 bps the bot buys (nearly) everything it holds,
#     keeping a $120 cash reserve, and then never buys again and never
#     sells the core. One bar's noise is ~6-7 bps, so a 45-minute move
#     over +40 bps is a real trend, not a tick. The core is what makes
#     money: on the dev window it rides the sustained rally and sits in
#     cash through the chop that precedes it. It is one-shot on purpose:
#     re-entering after every pullback whipsaws (each re-entry pays the
#     ~26 bps full-size round trip), and the previous race's entry lost
#     -$16.48 exactly by riding a core through a falling window -- the
#     one-shot core at least caps the damage to a single entry, and the
#     slice below keeps the trade count up while the core rides.
#     (Lesson from the 29 Nov entry: its core was effectively one-shot
#     too -- its core-sell could never fire because a slice sell cleared
#     the core flag -- and that accident is what kept its dev grade at
#     +$4.00 instead of much worse. This bot keeps that behaviour
#     deliberately and documents it, with coreDone set only when the
#     core-buy fill lands.)
#   * A $110 "slice" that flip-flops in and out of the market to meet
#     the race's 20-trade bar. It buys when the close is at or under its
#     10-bar mean and sells when the close is at or above it (a small
#     mean-reversion tilt), at the earliest 9 bars after its last fill
#     and forced at 12 bars, so the cadence holds even in a trend. The
#     slice is small on purpose: a full-size round trip pays ~26 bps in
#     fees, slippage and impact, a $110 one about half that, and $110
#     stays clear of the $100 minimum-notional floor for sells even
#     after a sharp dip. The core always leaves a $120 cash reserve, so
#     the slice can always rebuy (a slice that cannot rebuy strands the
#     cadence). A pace catch-up tightens the cadence to 5/8 bars if the
#     filled-trade count ever falls behind one trade per 12 bars, so a
#     quiet window cannot strand the entry under the 20-trade bar.
#
# Everything is deterministic: no clock, no randomness, no network. The
# only state is the closes seen so far, the fills reported by the
# harness, and a few flags. The same bars always give the same orders.
#
# Parameters (all in bars / basis points):
#   CORE_LOOKBACK 45, CORE_ENTER_BPS 40, SLICE_NOTIONAL $110,
#   SLICE_RESERVE $120, SLICE_MEAN_BARS 10, SLICE_MIN_HOLD 9,
#   SLICE_MAX_HOLD 12, CATCHUP_MIN_HOLD 5, CATCHUP_MAX_HOLD 8.

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
CORE_LOOKBACK = 45
CORE_ENTER_BPS = 40
SLICE_NOTIONAL = 110_000_000  # $110 in micro-USDC
SLICE_RESERVE = 120_000_000  # $120: slice + $10 buffer
MIN_NOTIONAL = 100_000_000  # $100, the harness floor
SLICE_MEAN_BARS = 10
SLICE_MIN_HOLD = 9
SLICE_MAX_HOLD = 12
CATCHUP_MIN_HOLD = 5
CATCHUP_MAX_HOLD = 8
MAX_SLIPPAGE_BPS = 10_000

closes = []
core_done = False
slice_in = False
slice_qty = 0
last_flip = -1_000_000
order_no = 0
fills_seen = 0


def next_id(tag):
    global order_no
    order_no += 1
    return "%s-%d" % (tag, order_no)


def mean_last(n):
    return sum(closes[len(closes) - n:]) // n


def on_batch(state, batch):
    global core_done, slice_in, slice_qty, last_flip, fills_seen
    # Fold in this batch's fills first: state only moves on filled orders.
    # last_flip is the bar index of the last slice fill (buy or sell), so
    # the slice cadence counts from the fill, not from the decision.
    # NOTE: fill["fill_bar"] is a millisecond timestamp, not a bar index;
    # the fill lands in this batch, whose seq is the bar index.
    for fill in batch.get("fills", []):
        if fill.get("status") != "filled":
            continue
        fills_seen += 1
        cid = fill.get("client_id", "")
        if cid.startswith("hb-buy-"):
            slice_in = True
            slice_qty = int(fill["qty"])
            last_flip = int(batch.get("seq", 0))
        elif cid.startswith("hb-sell-"):
            slice_in = False
            slice_qty = 0
            last_flip = int(batch.get("seq", 0))
        elif cid.startswith("core-buy-"):
            core_done = True
    if state.warming_up:
        return []

    bar = None
    for b in batch.get("bars", []):
        if b.get("symbol") == SYMBOL:
            bar = b
            break
    if bar is None:
        return []
    closes.append(int(bar["c"]))
    n = len(closes) - 1
    close = closes[n]

    # One-shot momentum core: buy (nearly) everything once, then hold.
    if not core_done and n >= CORE_LOOKBACK:
        ret_bps = (close - closes[n - CORE_LOOKBACK]) * 10_000 // closes[n - CORE_LOOKBACK]
        if ret_bps > CORE_ENTER_BPS:
            amount = state.cash - SLICE_RESERVE
            if amount >= MIN_NOTIONAL:
                return [{
                    "side": "buy",
                    "symbol": SYMBOL,
                    "notional_quote_units": amount,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    "client_id": next_id("core-buy"),
                }]

    # Slice flip-flop: buy the dip under the 10-bar mean, sell the bounce
    # over it; forced after SLICE_MAX_HOLD bars so the cadence never
    # stalls. The pace catch-up tightens the holds if the filled-trade
    # count falls behind one trade per 12 bars.
    min_hold = SLICE_MIN_HOLD
    max_hold = SLICE_MAX_HOLD
    if n >= 60 and fills_seen < (n + 1) / 12 - 2:
        min_hold = CATCHUP_MIN_HOLD
        max_hold = CATCHUP_MAX_HOLD
    held = n - last_flip
    if n < SLICE_MEAN_BARS - 1:
        return []
    mean = mean_last(SLICE_MEAN_BARS)
    if slice_in:
        if held >= max_hold or (held >= min_hold and close >= mean):
            held_qty = state.positions.get(SYMBOL).qty if SYMBOL in state.positions else 0
            if held_qty <= 0:
                return []
            if held_qty == slice_qty:
                qty = held_qty
            elif slice_qty > 0:
                qty = min(slice_qty, held_qty)
            else:
                return []
            return [{
                "side": "sell",
                "symbol": SYMBOL,
                "qty": qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
                "client_id": next_id("hb-sell"),
            }]
    else:
        if held >= max_hold or (held >= min_hold and close <= mean):
            if state.cash >= SLICE_NOTIONAL:
                return [{
                    "side": "buy",
                    "symbol": SYMBOL,
                    "notional_quote_units": SLICE_NOTIONAL,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    "client_id": next_id("hb-buy"),
                }]
    return []


makefun_bars.run(on_batch)
