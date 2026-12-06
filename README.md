# btc-ledger-makefun

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Oxyz6968/btc-ledger-makefun/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Oxyz6968/btc-ledger-makefun/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A conservative trend-following bot for make.fun's BTC Ledger bounty. It starts with 1 BTC of paper money and trades ETH, SOL and RAY against BTC on 15-minute candles, and it is scored on the BTC it finishes with times one minus its worst drawdown — so it is built to keep the drawdown tiny first and take profit second. It holds BTC unless an asset proves a strong uptrend (fast SMA(32) above slow SMA(96) with 32-candle momentum over +1.2%), risks 25% of total holdings per position, exits patiently on a confirmed trend break, and a portfolio guard flattens everything and sits out a day if equity ever gives back 2.5% from its peak. On the kit's practice window it scores 1.0207 (final 1.0363 BTC, worst drawdown 1.50%, 5 trades) against the kit momentum baseline's 0.6209. The full strategy statement is in STRATEGY.md.

## Run it

```sh
python3 main.py
```

The bot reads one BTC-quoted candle JSON line per line on stdin and answers one decision line per candle on stdout, until end of input. Python 3.13, standard library only, no network.

---

<sub>Entered on [make.fun](https://make.fun/?ref=44pvsacx&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
