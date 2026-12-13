# XAUUSD M5 validation report

Executed using the published m5-engine.js on the third-party historical sample. No synthetic market-performance metrics.

```json
{
  "source": "https://github.com/getdata-finance/xauusd-5m-ohlcv-metals-historical-data/blob/main/XAUUSD_5m.csv",
  "sourceBlob": "f1496e97c406794e4a1287dfdb7d0058407c8c61",
  "engineBlob": "83ff9a447a6cbd21aa3c742af3561786e695a1cd",
  "bars": 35954,
  "gaps": 136,
  "first": "2026-03-26T02:30:00.000Z",
  "last": "2026-09-25T20:40:00.000Z",
  "holdoutStart": "2026-08-20T18:15:00.000Z",
  "holdoutBars": 7191,
  "cost": {
    "spread": 0.25,
    "slippage": 0.05,
    "commission": 0.02,
    "risk": 0.005
  },
  "folds": [
    {
      "start": "2026-06-09T08:45:00.000Z",
      "end": "2026-06-26T10:40:00.000Z",
      "p": {
        "adx": 25,
        "stop": 2,
        "rr": 2
      },
      "trades": 10,
      "win": 70,
      "pf": 3.091053498490932,
      "ret": 2.8509714903583117,
      "dd": 0.515116160420205
    },
    {
      "start": "2026-06-26T10:45:00.000Z",
      "end": "2026-07-15T15:35:00.000Z",
      "p": {
        "adx": 25,
        "stop": 2,
        "rr": 2
      },
      "trades": 8,
      "win": 37.5,
      "pf": 0.5893774091797256,
      "ret": -1.0755193765117466,
      "dd": 1.561281372685344
    },
    {
      "start": "2026-07-15T15:40:00.000Z",
      "end": "2026-08-03T16:55:00.000Z",
      "p": {
        "adx": 25,
        "stop": 2,
        "rr": 2
      },
      "trades": 9,
      "win": 44.44444444444444,
      "pf": 1.0470095710912055,
      "ret": 0.12397120339704415,
      "dd": 1.3378907421534603
    },
    {
      "start": "2026-08-03T17:00:00.000Z",
      "end": "2026-08-20T18:00:00.000Z",
      "p": {
        "adx": 30,
        "stop": 1,
        "rr": 2
      },
      "trades": 3,
      "win": 66.66666666666667,
      "pf": 3.5233372314927602,
      "ret": 1.373700506801634,
      "dd": 0.5443983030318122
    }
  ],
  "walk": {
    "trades": 30,
    "win": 53.333333333333336,
    "pf": 1.4482923050150973,
    "ret": 3.2703249966314463,
    "dd": 1.9992332297383404
  },
  "final": {
    "trades": 7,
    "win": 57.142857142857146,
    "pf": 2.3518833791350993,
    "ret": 2.228126660521923,
    "dd": 1.0626450943489851
  },
  "finalParams": {
    "adx": 30,
    "stop": 1,
    "rr": 2
  },
  "stress": {
    "trades": 7,
    "win": 57.142857142857146,
    "pf": 2.1120706172513386,
    "ret": 1.9496136876230752,
    "dd": 1.1277687484316814
  },
  "targetsMet": false,
  "dataCaveat": "Third-party public historical OHLCV sample described by its publisher as XAUUSD; not independently reconciled to broker quotes. Assumed costs, no actual bid/ask or news calendar.",
  "method": "Parameters chosen on rolling 40% training bars; four 10% chronological windows then final 20% holdout. Cost stress uses same final parameters, no re-optimization. Closed-trade drawdown, compounded fractional risk."
}
```

This is a research result, not a recommendation. The sample does not prove future profitability or generalization. No further parameter tuning on the holdout should be treated as independent validation.
