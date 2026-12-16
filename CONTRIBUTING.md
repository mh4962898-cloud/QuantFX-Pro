# Contributing to QuantFX-Pro

QuantFX-Pro is an early-stage research tool, not a trading service. Contributions that improve reproducibility, data quality, correctness, accessibility or documentation are welcome.

## Getting started

Clone the repository, open `index.html` or `research.html` in a browser, and use Node.js 22 or newer for engine regression tests:

```sh
node --test tests/m5-engine.test.cjs
```

## Reporting problems

Open a GitHub issue with the version or commit, browser or Node version, reproduction steps, expected and actual results, and a small non-sensitive data fixture when possible. Do not upload credentials, account details or data you cannot redistribute.

## Submitting changes

Use a focused branch and pull request. Explain the problem, proposed change, test commands actually run, and any limitations. Add regression coverage for behavioral changes. Keep historical performance separate from synthetic fixtures. For strategy claims, report data source, dates, costs, trade count, validation splits and negative results; do not tune on the final holdout and call it independent validation.

Maintainers should review correctness, reproducibility, licensing and security before merging. Publish releases only when the changes and validation results are documented.
