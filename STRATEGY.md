# Strategy — BTC Ledger: keep the BTC, take only the trends that pay

The bot trades ETH, SOL and RAY against BTC on 15-minute candles, starting from 1 BTC of paper
money. The score is **final BTC × (1 − worst drawdown)**, so the strategy is ordered by that
formula: first never give back much, then grow what is kept. A bot that never trades keeps
exactly 1.000 BTC but ranks below every bot that traded, so the bot must trade — rarely, and
only when the odds are stacked.

## The one-paragraph version

Hold BTC. For each asset, follow its BTC-quoted closes with a fast SMA(32) / slow SMA(96) trend
filter and a 32-candle momentum check. When the fast average is above the slow one **and**
momentum over the last 32 candles exceeds **+1.2%**, buy **25% of total holdings**. Sell the
whole position when the fast average falls **0.5% below** the slow one, or when the position is
**3.5% under its cost**. If the whole portfolio's equity ever gives back **2.5%** from its peak,
sell everything, rebase the peak, and block all buys for **96 steps (24 h)**. Never hold
positions worth more than **60%** of total holdings; never re-buy an asset within **12 steps**
of selling it; never signal-exit a position younger than **8 steps**.

## Why so selective

- **Fees and the 20% minimum trade punish activity.** Every fill pays 0.3%, and no order may be
  smaller than 20% of total holdings, so position changes are coarse and each round trip costs
  ~0.6% of the slice traded before any price move. The kit's own candle-momentum baseline makes
  440 trades on the practice window and finishes with 0.788 BTC and a 21.2% drawdown
  (score 0.621). Churn is the main way to lose this bounty.
- **Entries demand proof.** A +1.2% move over 8 hours with the fast average already above the
  slow one means the bot only joins moves that have survived a full day of candles. On the
  practice window, loosening the entry to +0.5% roughly doubled the trade count and turned the
  score negative; tightening it is what made the bot profitable there.
- **Exits are patient, stops are not.** The trend exit carries 0.5% of hysteresis so one bad
  candle cannot shake the bot out of a rising position; the −3.5% cost stop and the −2.5%
  portfolio guard are the hard protection, and they fire immediately, minimum-hold or not.
- **The drawdown guard defends the multiplier.** Because the score multiplies final BTC by
  (1 − worst drawdown), a single 10% slide costs more than most rallies earn. After a guard
  trip the bot sits in BTC for a day rather than revenge-trading the same falling market.

## Bookkeeping

The bot keeps an exact integer replica of the replay's ledger — BTC balance, quantities,
pending orders, latest closes — so every percentage is computed on the replay's own total
holdings, and a buy is only sent when the replica shows it will be accepted. Orders fill at the
next candle's open; the replica applies a fill when that candle arrives and drops an order whose
asset skipped a step, exactly as the replay does. All arithmetic is integer arithmetic: no
floats, no randomness, no clock, no network — two runs on the same candles give the same
decisions, and the whole 288-step window is answered in well under a second.

## Practice-window results (kit dataset, 2026-12-01 → 2026-12-04, our exact replica of the grader)

| bot | final BTC | worst drawdown | score | trades |
| --- | --- | --- | --- | --- |
| this bot | 1.0363 | 1.50% | **1.0207** | 5 |
| never trades | 1.0000 | 0.00% | 1.0000 (ranks below all traders) | 0 |
| kit momentum baseline | 0.7880 | 21.20% | 0.6209 | 440 |

On a mirrored copy of the practice window (every asset's prices inverted, a synthetic bear
market) the bot scores 0.9473 with a 2.69% drawdown — it loses a little to bear-market rallies,
which is the known cost of a long-only trend filter, and stays far clear of the baseline's
0.5568 on the same tape. Parameters were chosen for the best *worst* result across the full
window, both halves, and the mirrored window, not for the best single number.
