# QuantFX Pro • Angel One and Dhan futures scanner

[Open FlowDesk](https://mh4962898-cloud.github.io/QuantFX-Pro/scanner.html) · [Download source ZIP](https://github.com/mh4962898-cloud/QuantFX-Pro/archive/refs/heads/main.zip)

## TradingView Pine v6 · selection release 1.1.0

1. Open [TradingView Pine](https://mh4962898-cloud.github.io/QuantFX-Pro/scanner.html?v=1.1.2&tab=pine) and choose **Copy Pine Script** or [open the source](QuantFX-Pro.pine). Paste it into a new indicator in TradingView Pine Editor. Save, add it to a regular five-minute NSE futures chart and mark it as a favorite.
2. In [Pine Screener](https://www.tradingview.com/pine-screener/), use one near-month stock future per underlying. Select QuantFX-Pro and **5m** with regular candles. Check that OI is available. The scanner excludes unavailable OI and evaluates only completed bars. Confirm your scan allowance before running. No scan is started by opening this site.
3. Keep the **whole watchlist**, including rows where Side equals zero. The site needs unfiltered change data for the peer comparison. Copy or prepare the data as a tab-separated or comma-separated table with the exact header below. This is a manual transfer. Do not paste passwords, tokens or account details.

```text
Symbol,Side,RVOL,MovePct,OIPct,ADX,DateIST,CloseIST,Ready,Industry
```

4. Use one date and time across the table. Enter dates like 20261217 and candle close times like 1000. Use plain numbers without thousands separators or percent signs. MovePct and OIPct are percentage points. Use root stock symbols such as SBIN, or NSE:SBIN1!. For dated contracts replace the contract identifier with its underlying stock symbol. Do not include index futures or options.
5. The indicator provides eight numeric plots. Side 1 and -1 are provisional directions and 0 is neutral. Ready 0 excludes the row from ranking. A valid MovePct can still contribute to the industry mean. Industry is an optional extra column you supply. For the closest match use the same industry classifications as the broker scanner for **every** row. When omitted, the board uses its built-in approximate groups and skips unmapped stocks. The [Pine Screener restrictions](https://www.tradingview.com/support/solutions/43000742436/) prevent automatic use of the industry field in Pine.
6. Choose **Rank long & short**. The result is a fixed snapshot. Only the Stock selection tab uses this import. Other analytics need candle data. Clear the snapshot to return to the current broker or CSV selection. A scan may return fewer than six stocks. An unavailable feed is not evidence of no opportunities.

Pine checks the 15-minute opening range, volume, OI, Nifty relative strength, VWAP, ADX and directional movement. Website ranking uses the supplied candidate flag and rechecks the numeric thresholds and peer direction. It cannot reconstruct candles from the summary. Contract rolls, incomplete watchlists, provider timestamps and rounding may change the results. A Pine alert is a prefilter, not a ranked result.

## Getting started on a private PC

1. Extract the ZIP. Install Python 3.10 or newer. No extra packages are required.
2. In the extracted directory run `py scanner.py` on Windows or `python3 scanner.py` on macOS/Linux. The server opens [the local dashboard](http://127.0.0.1:8765/). Keep the terminal running. Use a private PC and never expose port 8765.
3. Choose **Broker login** and select **Angel One API** or **Dhan API** under Connect market data. The separate external links open official broker websites. Their login cookies do not connect this scanner.
4. **Angel One** requires a [SmartAPI](https://smartapi.angelone.in/) key, client ID, public IPv4, PIN and current TOTP. **Dhan** requires your Dhan client ID and a current DhanHQ access token from [Dhan Web](https://web.dhan.co/). Check your broker's market data permissions, token expiry, IP requirements and any applicable fees. Dhan profile verification alone does not confirm data access.
5. Enter credentials only at the local address you started. They go to the loopback service and then to the selected broker over HTTPS. The public site has no credentials form. Do not share credentials in chat or GitHub. Use read-only permissions where available. The app does not place orders. Click the connected broker name then Disconnect to stop the local session. Stopping Python also clears the process. Revoke tokens separately with your broker. Saved charts, journal entries and manual drawings remain in browser storage.

Market chart opens Google Finance for the intraday view or TradingView for interval charts in a new tab. Choose an NSE stock or index. Check timestamps and symbol availability. TradingView can show delayed data and its public embed did not support the NSE symbols tested. Live futures screening requires an authenticated local broker session. There is no order submission, notification service or hosted credential form.

## Historical CSV replay without a broker

On the public dashboard choose Broker login, set the IST cutoff and select Scan CSV. The file is processed in your browser. Use plain UTF-8 comma-separated rows without quoted commas. Use one near-month contract per stock, include the NIFTY index, and order rows within each symbol by ascending five-minute candle start in IST.

```csv
symbol,industry,expiry,timestamp,open,high,low,close,volume,oi
NIFTY,,,2026-12-17 09:15,100,102,99,101,0,
EXAMPLE,Banks,2026-12-29,2026-12-17 09:15,100,102,99,101,200,1000
```

These two illustrative rows only show formatting. Supply the complete session from 09:15 for every symbol through the cutoff and at least 150 completed bars per future including prior sessions. Use positive OI on the last two bars. Include industry peers. At 10:00 the last included candle starts at 09:55. The ranking covers only supplied symbols. Demo layout is separate and synthetic.

Select a ranked card to draw positions or rectangles in Workspace. Backtest reviews manually drawn positions on available candles, with a 15:00 IST cutoff, stop first for same-bar conflicts, assumed fills and no costs. Save chart, Journal and reports use browser storage. The order book is an optional top-five snapshot for local broker results. Neither the TradingView chart nor manual drawings drive selection.

## How the watchlist works

Every five minutes from 09:35 through 14:55 IST on weekdays, the scanner requests completed five-minute candles for Nifty 50 and the nearest unexpired NFO stock futures from the selected broker’s instrument master. Holidays, login problems, unavailable data or timeouts can prevent a scan. The industry filter requires the Nifty 500 CSV and at least two other available futures with the same industry tag. Unmapped stocks cannot qualify.

The last candle must cross the first 15 minutes' high or low on a closing basis, agree with its own candle direction and session VWAP (volume-weighted typical price), and have more than twice the average volume of the preceding 20 bars, including prior sessions when needed. Long candidates must have positive returns above Nifty since the open. Shorts must have negative returns below Nifty. The average return of at least two other futures in the industry must agree with the direction. The last two completed five-minute OI readings must show an increase. A close must cross session VWAP in the chosen direction within the last three completed bars and finish on that side. Wilder ADX(14) over 150 bars must exceed 25 with matching directional movement. Of the last three close-to-close moves, at least two including the latest must agree. Net movement must cover at least 60% of the total absolute movement. Each side ranks independently by relative volume and shows up to three names. Partial coverage can affect rankings. The error count includes failed OI requests.

The dashboard adds sector flow, price charts and the metrics behind each selection. Scans can take several minutes. Results expire at the next five-minute boundary. No trades are placed or tracked.

## Verification

Run `python -m unittest test_scanner test_brokers test_review` with synthetic fixtures. This does not validate profitability, credentials, live feeds or fills. Compare timestamps, tick size, expiry, prices and OI with your broker before paper testing. Check the [SmartAPI documentation](https://smartapi.angelone.in/docs/ResponseStructure) if login or data formats change.

## Local scanner 1.1.2

If the live Nifty five-minute series fails validation, the scanner requests one-minute candles once and requires every minute from 09:15 IST through the last completed bar. Authentication and rate-limit errors such as HTTP 401, 403 and 429 stop the current attempt. Two empty responses lead to historical review. With incomplete Nifty data, available futures can still populate Sector Flow. Selections and OI ranking stay paused until the benchmark is complete. The next scan runs at the next five-minute boundary.

For an update, stop the local server, extract the latest main ZIP into a new folder, run `python scanner.py` there and reconnect. Report only the displayed error code. Never share broker credentials.

### Dhan access

The scanner checks the profile's Data API plan independently of Client ID verification. If inactive, check Dhan Web → Profile → Get Trading & Data APIs → Data APIs. For 806 or DH-902 verify data access. For 807–810 or DH-901 check the Client ID and reconnect locally with a new token. An HTTP 401 or 403 alone cannot identify the cause. The scanner stops on denial and clears the results until reconnection. TradingView subscriptions do not configure this connection.
