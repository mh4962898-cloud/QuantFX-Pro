# QuantFX Pro

An early-stage, browser-based open-source Forex backtesting prototype. No brokerage connection or live trading.

## Getting started

Download `index.html` and open it in a modern browser. Select a chronological CSV with `open,high,low,close` headers, set the strategy parameters and run the backtest. Prices must be positive and rows must be in oldest-first order. Data stays in your browser.

## Implemented

- EMA crossover long/short signals, with entries at the following bar open.
- Configurable percentage stop, reward/risk and round-trip trading cost.
- Trade count, win rate, profit factor, summed trade returns, closed-trade drawdown and return curve.

## Assumptions and limitations

One position at a time; stop takes precedence when both stop and target occur in one bar. Adverse stop gaps use the bar open. Positions still open at the last bar are closed at its close. Returns are summed rather than compounded; this is not a portfolio simulation. CSV parsing supports simple comma-separated OHLC data, and chronological order is assumed, not verified. No separate bid/ask prices, liquidity model, or live quotes. No independently validated performance claims. Automated tests and browser validation are still needed.

## Roadmap

Candlestick charts, trade exports, test fixtures, strategy optimization with out-of-sample validation, and additional CSV formats.

Contributions and reproducible bug reports are welcome. For educational research only; not financial advice.
