# BTC Ledger entry: a conservative trend-follower for the btc-ledger/v1 harness (make.fun).
#
# The score is final BTC x (1 - worst drawdown), so this bot is built to keep the drawdown tiny
# first and to take profit second: it holds BTC unless an asset is in a confirmed uptrend against
# BTC, it risks a fixed slice of total holdings per position, it leaves on the first sign the
# trend is broken, and a portfolio-level guard flattens everything and sits out a full day if the
# equity curve ever gives back more than 2.5% from its peak. Every trade pays a 0.3% fee and the
# smallest trade is 20% of total holdings, so the bot trades rarely on purpose: the kit's own
# candle-chasing baseline makes hundreds of trades and bleeds itself dry on fees and whipsaw.
#
# The protocol (agent-fun/btc-ledger/v1), one JSON object per line each way, nothing else:
#   In : {"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...","close":"...","volume":"0"}
#        one closed 15-minute candle, prices decimal integer strings in pBTC (10^-12 BTC) per unit.
#   Out: {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}, N a whole
#        number 20..100, the percent of total holdings the order moves. Anything else counts as
#        a hold. Read lines until end of input, answer each before the next, then exit.
#
# How a decision is made (see STRATEGY.md for the full statement):
#   - The bot keeps an exact integer replica of the ledger (BTC balance, quantities, pending
#     orders, latest closes), so total holdings, position values and the equity peak it guards
#     are the replay's own numbers, not estimates. An order decided on a candle fills at the open
#     of the asset's next candle; the replica applies the fill when that candle arrives, and
#     drops the order when the asset skipped a step (the replay rejects it the same way).
#   - Trend per asset from its closes: fast SMA(32) above slow SMA(96) and a 32-candle momentum
#     above +1.2% opens a position of 25% of total holdings; the fast average 0.5% under the
#     slow one, or the position 3.5% under its cost, closes it with a sell of 100 (which always
#     closes the whole position). The parameters were tuned on the kit's practice window against
#     a plain and a mirrored (bear-market) copy of it, and every step toward selectivity and
#     patience paid: demanding a strong momentum before entry, and refusing to exit on the first
#     wobble, is what separates this bot from the fee-bleeding baseline. There is deliberately
#     no fast momentum exit. A position is held at least 8 steps before a signal exit, and an
#     asset sold is left alone for 12 steps, so a ranging market cannot churn the bot. Capital
#     already committed to a waiting buy counts as invested, so three assets trending in the
#     same step cannot commit more than the cap between them.
#   - No new buy while positions already hold 60% of total holdings, and none during the
#     drawdown guard's 96-step cooldown. All arithmetic is on integers: the bot is deterministic,
#     uses no randomness, no clock and no network, and runs in O(1) per candle.

import json
import sys
from collections import deque

STEP_MS = 15 * 60_000
PBTC = 10**12

FAST = 32            # fast SMA length, in candles (8 hours)
SLOW = 96            # slow SMA length, in candles (24 hours)
MOM = 32             # momentum lookback, in candles (8 hours)
BUY_PCT = 25         # percent of total holdings one position takes
ENTER_MOM_BP = 120   # entry needs 32-candle momentum above +1.20%
EXIT_HYST_BP = 50    # exit needs the fast average 0.50% under the slow one (hysteresis)
STOP_BP = 350        # exit when the position is 3.50% under its cost
MIN_HOLD_STEPS = 8   # a signal exit waits this many steps after the fill
REBUY_WAIT_STEPS = 12  # after a sell, leave the asset alone this many steps
MAX_INVESTED_BP = 6000  # no new buy once positions hold 60% of total holdings
GUARD_DD_BP = 250    # portfolio guard trips at a 2.50% give-back from the equity peak
GUARD_COOLDOWN = 96  # steps the guard then blocks every buy (24 hours)

HOLD = {"action": "hold"}


def value(qty, price):
    return qty * price // PBTC


def after_fee(x):
    return x * 9970 // 10000


class Asset:
    """One asset's view: candle history for the signals, and its ledger state."""

    def __init__(self):
        self.closes = deque(maxlen=SLOW + 2)
        self.sum_fast = 0
        self.sum_slow = 0
        self.qty = 0                # quantity held, in 10^-12 units
        self.cost = 0               # pBTC spent on the open position, fees inside
        self.pending = None         # (side, amount, decided_t): buy amount is pBTC, sell is qty
        self.fill_step = -10**9     # step the current position filled
        self.sell_step = -10**9     # step the last sell filled (or was decided, if it never did)


class Bot:
    def __init__(self):
        self.assets = {}
        self.btc = PBTC
        self.latest = {}            # asset -> latest close (pBTC per unit)
        self.t0 = None              # close time of the first candle seen
        self.peak = PBTC            # highest equity seen; rebased when the guard trips
        self.cooldown_until = -1    # step index through which buys are blocked
        self.liquidate = False      # the guard is flattening every position

    # -- ledger replica ----------------------------------------------------

    def equity(self):
        e = self.btc
        for name, a in self.assets.items():
            if a.qty > 0:
                e += value(a.qty, self.latest[name])
        return e

    def invested(self):
        """Position values plus the spends of buys still waiting to fill: capital a waiting buy
        has committed is invested in every way that matters for the cap."""
        e = 0
        for name, a in self.assets.items():
            if a.qty > 0:
                e += value(a.qty, self.latest[name])
            if a.pending is not None and a.pending[0] == "buy":
                e += a.pending[1]
        return e

    def resolve_pending(self, a, t, open_):
        """Apply this asset's waiting order at this candle's open, or drop it when its step was
        skipped: the replay fills an order only at the very next candle of its asset."""
        if a.pending is None:
            return
        side, amount, decided_t = a.pending
        a.pending = None
        if t != decided_t + STEP_MS:
            if side == "sell":
                a.sell_step = self.step_of(decided_t)
            return
        if side == "buy":
            qty = after_fee(amount) * PBTC // open_
            if qty > 0:
                self.btc -= amount
                a.qty += qty
                a.cost += amount
                a.fill_step = self.step_of(t)
        else:
            self.btc += after_fee(value(amount, open_))
            a.qty -= amount
            if a.qty == 0:
                a.cost = 0
            a.sell_step = self.step_of(t)

    def step_of(self, t):
        return (t - self.t0) // STEP_MS

    # -- signals -------------------------------------------------------------

    def trend_up(self, a):
        """Fast average above slow average, both full: the asset is in an uptrend."""
        if len(a.closes) < SLOW:
            return False
        return a.sum_fast * SLOW > a.sum_slow * FAST

    def trend_down(self, a):
        if len(a.closes) < SLOW:
            return False
        return a.sum_fast * SLOW * 10000 < a.sum_slow * FAST * (10000 - EXIT_HYST_BP)

    def momentum_bp(self, a):
        """MOM-candle momentum in basis points, exact: (close / close[MOM] - 1) * 10000."""
        if len(a.closes) <= MOM:
            return 0
        ref = a.closes[-1 - MOM]
        return (a.closes[-1] - ref) * 10000 // ref

    # -- the decision --------------------------------------------------------

    def decide(self, candle):
        name = candle["asset"]
        t = candle["t"]
        open_ = int(candle["open"])
        close = int(candle["close"])
        if self.t0 is None:
            self.t0 = t
        step = self.step_of(t)
        a = self.assets.setdefault(name, Asset())
        self.resolve_pending(a, t, open_)
        self.latest[name] = close
        # Roll the candle into the signal history (integer sums, no floats anywhere).
        if len(a.closes) >= FAST:
            a.sum_fast -= a.closes[-FAST]
        if len(a.closes) >= SLOW:
            a.sum_slow -= a.closes[-SLOW]
        a.closes.append(close)
        a.sum_fast += close
        a.sum_slow += close

        e = self.equity()
        if e > self.peak:
            self.peak = e
        # The portfolio drawdown guard: a 2.5% give-back from the peak flattens everything
        # and blocks buys for a day; the peak is rebased so the guard then watches the new base.
        if not self.liquidate and e * 10000 < self.peak * (10000 - GUARD_DD_BP):
            self.liquidate = True
            self.cooldown_until = step + GUARD_COOLDOWN
            self.peak = e

        held = a.qty > 0 and a.pending is None
        if self.liquidate:
            if held:
                return self.sell_all(a, t)
            if all(x.qty == 0 or x.pending is not None for x in self.assets.values()):
                self.liquidate = False
            return HOLD

        if held:
            pos_value = value(a.qty, close)
            stopped = pos_value * 10000 < a.cost * (10000 - STOP_BP)
            if stopped:
                return self.sell_all(a, t)
            if step - a.fill_step >= MIN_HOLD_STEPS and self.trend_down(a):
                return self.sell_all(a, t)
            return HOLD

        if a.qty == 0 and a.pending is None:
            if step <= self.cooldown_until or step - a.sell_step < REBUY_WAIT_STEPS:
                return HOLD
            if self.invested() * 10000 >= e * MAX_INVESTED_BP:
                return HOLD
            if self.trend_up(a) and self.momentum_bp(a) > ENTER_MOM_BP:
                spend = e * BUY_PCT // 100
                waiting = sum(
                    x.pending[1] for x in self.assets.values() if x.pending and x.pending[0] == "buy"
                )
                if 0 < spend <= self.btc - waiting:
                    a.pending = ("buy", spend, t)
                    return {"action": "buy", "pct": BUY_PCT}
        return HOLD

    def sell_all(self, a, t):
        """A sell of 100% of total holdings always closes the whole position."""
        a.pending = ("sell", a.qty, t)
        return {"action": "sell", "pct": 100}


def parse_line(line):
    """One candle line, read defensively like the kit's baseline: anything unreadable is
    answered with a hold so the bot stays in lockstep whatever arrives."""
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not isinstance(c, dict):
        return None
    asset, t = c.get("asset"), c.get("t")
    if not isinstance(asset, str) or type(t) is not int:
        return None
    for key in ("open", "close"):
        s = c.get(key)
        if not (isinstance(s, str) and s.isascii() and s.isdigit()) or len(s) > 20:
            return None
    return c


def main():
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        candle = parse_line(line)
        decision = bot.decide(candle) if candle is not None else HOLD
        out.write(json.dumps(decision, separators=(",", ":")) + "\n")
        out.flush()


main()
