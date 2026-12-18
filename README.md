# QuantFX-Pro 1.1.1

**[Stock selection](https://mh4962898-cloud.github.io/QuantFX-Pro/scanner.html?v=1.1.1)** · [TradingView Pine](https://mh4962898-cloud.github.io/QuantFX-Pro/scanner.html?v=1.1.1&tab=pine) · [Pine source](QuantFX-Pro.pine) · [Setup and rules](SCANNER.md)

After hours, the local broker scanner loads the last complete 09:15–15:30 IST session for Sector Flow and candlestick review. Historical moves are kept separate from live selections. Download the latest ZIP, restart the local scanner and reconnect to upgrade.

This release ranks up to three long and three short NSE stock futures by relative volume. It has no automated entry, exit, stop-loss or order logic for the watchlist. The drawing tools and separate Forex research pages remain available.

| Data source | Where it runs | How to use it |
| --- | --- | --- |
| TradingView Pine v6 | TradingView + dashboard | Run the indicator on your futures watchlist and paste the full snapshot into TradingView Pine. |
| Angel One or Dhan | Local PC | Run `python scanner.py`, then choose Broker login on the local page. |
| Historical bars | Browser | Broker login → Scan CSV with your own timestamped data and cutoff. |

The public site cannot access broker or TradingView sessions. A blank watchlist means no input has been loaded. No qualifying setups means the supplied data has been screened. Demo data is illustrative. Real-account access, Pine compilation and trading performance are unverified.

## Verification

Run `python -m unittest test_scanner test_brokers test_review` and `node --test tests/*.cjs` on synthetic fixtures. The tests also compare the embedded Pine source to the standalone file. They do not run TradingView.

## Forex backtester

Download `forex.html` and open it in a modern browser. Select a chronological CSV with `open,high,low,close` headers, set the strategy parameters and run the backtest. Prices must be positive and rows must be in oldest-first order. Data stays in your browser.

## Implemented

- EMA crossover long/short signals, with entries at the following bar open.
- Configurable percentage stop, reward/risk and round-trip trading cost.
- Trade count, win rate, profit factor, summed trade returns, closed-trade drawdown and return curve.

## Assumptions and limitations

One position at a time; stop takes precedence when both stop and target occur in one bar. Adverse stop gaps use the bar open. Positions still open at the last bar are closed at its close. Returns are summed rather than compounded; this is not a portfolio simulation. CSV parsing supports simple comma-separated OHLC data, and chronological order is assumed, not verified. No separate bid/ask prices, liquidity model, or live quotes. No independently validated performance claims. Automated tests and browser validation are still needed.

## Roadmap

Candlestick charts, trade exports, test fixtures, strategy optimization with out-of-sample validation, and additional CSV formats.

Contributions and reproducible bug reports are welcome. For educational research only; not financial advice.

## XAUUSD M5 Research Lab

- [Open research lab](https://mh4962898-cloud.github.io/QuantFX-Pro/research.html)
- [Engine source](m5-engine.js)
- [Historical validation report](VALIDATION-M5.md)
- [Third-party XAUUSD M5 sample](https://github.com/getdata-finance/xauusd-5m-ohlcv-metals-historical-data/blob/main/XAUUSD_5m.csv) (publisher's historical data; not independently reconciled to broker prices).

The M5 lab uses EMA, ADX and ATR with chronological walk-forward windows, a separate final 20% holdout, estimated trading costs and trade CSV export. In the reported sample it did **not** meet the minimum trade count or win-rate research targets. The original forex.html is retained. Browser deployment and live trading have not been independently validated. No claim of future profitability.

## Test the M5 engine

From the repository root, run the following command with Node.js 22 or later. No package installation or market data download is required.

```sh
node --test tests/m5-engine.test.cjs
```

The ten checks use synthetic bars to exercise CSV validation, indicator timing, order execution, costs, statistics and the holdout split. For example, when a price gap crosses a stop, the tests check that both long and short positions exit at the opening price. These checks do not measure trading performance or cover the separate `forex.html` prototype.

See [CONTRIBUTING.md](CONTRIBUTING.md) for bug reports and pull requests.

