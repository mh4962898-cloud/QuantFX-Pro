# QuantFX Pro

Open-source research tools for Forex backtesting and Indian stock futures screening. No order placement.

## NSE futures scanner

[Angel One and Dhan setup and methodology](SCANNER.md) · [QuantFX-Pro FlowDesk](https://mh4962898-cloud.github.io/QuantFX-Pro/scanner.html)

Run the local Python scanner with Angel One or Dhan for a read-only watchlist of up to three long and three short near-month stock futures. The website links to Google Finance and TradingView charts and can screen your own historical CSV. Only the optional layout demo uses fictional data. Broker connectivity and trading performance have not been verified.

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

