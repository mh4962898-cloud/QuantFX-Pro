# QuantFX Pro • Angel One futures scanner

[Preview fictional examples](https://mh4962898-cloud.github.io/QuantFX-Pro/scanner.html) · [Download source ZIP](https://github.com/mh4962898-cloud/QuantFX-Pro/archive/refs/heads/main.zip)

## Getting started on a private PC

1. Extract the ZIP. Install Python 3.10 or newer. No extra packages are required.
2. Set up an [Angel One SmartAPI](https://smartapi.angelone.in/) app with historical candles and open interest access. Use a market-data-only key if available. Check the broker's IP requirements.
3. In the extracted folder containing both scanner files, open a terminal. On Windows run `py scanner.py`. On macOS or Linux run `python3 scanner.py`.
4. Enter your public IPv4, SmartAPI key, client ID, PIN and current TOTP only in the local terminal. Never put secrets in chat, GitHub, screenshots, or a public demo. The script sends login information and device/network headers to Angel One over HTTPS. It keeps the session in process memory. Do not use a shared PC or expose the local port.
5. The dashboard opens at [127.0.0.1](http://127.0.0.1:8765/). Keep the terminal running. Ctrl+C stops scanning locally. Revoke the broker session separately if needed. Restart to sign in again.

Opening scanner.html directly or via Pages always shows fictional examples. Live access requires a working broker session on the same machine. There is no order submission, notification service or hosted credential form.

## How the watchlist works

Every five minutes from 09:35 through 14:55 IST on weekdays, the scanner requests completed five-minute candles for Nifty 50 and the nearest unexpired NFO stock futures from the Angel One master. Holidays, login problems, unavailable data or timeouts can prevent a scan. The industry filter requires the Nifty 500 CSV and at least two other available futures with the same industry tag. Unmapped stocks cannot qualify.

The last candle must cross the first 15 minutes' high or low on a closing basis, agree with its own candle direction and session VWAP (volume-weighted typical price), and have at least twice the average volume of the preceding 20 bars, including prior sessions when needed. Nifty and the mean industry peer return since the open must agree. The last two completed five-minute OI readings must show an increase. Results rank by relative volume. Partial coverage can affect rankings. The error count includes failed OI requests.

The breakout trigger is one tick beyond the signal bar and the stop one tick beyond its opposite edge. The illustrative target is three times the risk distance. This version does not wait for a retest. Requests run sequentially, so the watchlist can arrive minutes after the candle close. Ignore triggers already passed. Levels expire on the next five-minute boundary. The planned 15:00 exit is manual. No positions are tracked.

## Verification

Run `python -m unittest test_scanner` with synthetic fixtures. This does not validate profitability, credentials, live feeds or fills. Compare timestamps, tick size, expiry, prices and OI with your broker before paper testing. Check the [SmartAPI documentation](https://smartapi.angelone.in/docs/ResponseStructure) if login or data formats change.
