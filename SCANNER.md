# QuantFX Pro • Angel One and Dhan futures scanner

[Open FlowDesk](https://mh4962898-cloud.github.io/QuantFX-Pro/scanner.html) · [Download source ZIP](https://github.com/mh4962898-cloud/QuantFX-Pro/archive/refs/heads/main.zip)

## Getting started on a private PC

1. Extract the ZIP. Install Python 3.10 or newer. No extra packages are required.
2. In the extracted directory run `py scanner.py` on Windows or `python3 scanner.py` on macOS/Linux. The server opens [the local dashboard](http://127.0.0.1:8765/). Keep the terminal running. Use a private PC and never expose port 8765.
3. Choose **Broker login** and select **Angel One API** or **Dhan API** under Connect market data. The separate external links open official broker websites. Their login cookies do not connect this scanner.
4. **Angel One** requires a [SmartAPI](https://smartapi.angelone.in/) key, client ID, public IPv4, PIN and current TOTP. **Dhan** requires your Dhan client ID and a current DhanHQ access token from [Dhan Web](https://web.dhan.co/). Check your broker's market data permissions, token expiry, IP requirements and any applicable fees. Dhan profile verification alone does not confirm data access.
5. Enter credentials only at the local address you started. They go to the loopback service and then to the selected broker over HTTPS. The public site has no credentials form. Do not share credentials in chat or GitHub. Use read-only permissions where available. The app does not place orders. Click the connected broker name then Disconnect to stop the local session. Stopping Python also clears the process. Revoke tokens separately with your broker. Saved charts, journal entries and manual drawings remain in browser storage.

Market chart opens Google Finance for the intraday view or TradingView for interval charts in a new tab. Choose an NSE stock or index. Check timestamps and symbol availability. TradingView can show delayed data and its public embed did not support the NSE symbols tested. Live futures screening requires an authenticated local broker session. There is no order submission, notification service or hosted credential form.

## Browser replay without Angel One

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

Run `python -m unittest test_scanner` with synthetic fixtures. This does not validate profitability, credentials, live feeds or fills. Compare timestamps, tick size, expiry, prices and OI with your broker before paper testing. Check the [SmartAPI documentation](https://smartapi.angelone.in/docs/ResponseStructure) if login or data formats change.
