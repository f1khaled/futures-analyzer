# Tests

`node --test tests/*.test.mjs` (Node 20+, Python 3 for the verifier test). No dependencies.

- **indicators** — EMA/RSI/ATR/volume MA from `index.html` vs. independent implementations on real
  BTCUSDT data, and RSI vs. Wilder's textbook example.
- **situations** — every feature used by the situation rules is recomputed independently from raw
  archive candles/metrics; no look-ahead; rules fire exactly on their written conditions.
- **range** — the expected-movement band (`rangeAt`) vs. an independent recomputation, New York
  time slots across daylight-saving changes, refusal on short/broken history, and a sanity check
  on real BTC candles.
- **parse** — symbols pasted from the Binance app/site.
- **page** — the script parses, every referenced element exists, no external scripts.
- **verifier** — `tools/verify_report.py` re-derives a real self-test report from archive files.

Fixtures in `tests/fixtures/` are unmodified files from Binance's public archive (data.binance.vision).

## Verifying the live site
Open the site → «🔧 فحص البيانات» (or add `#selftest` to the URL) → run → «نسخ التقرير».
After that UTC day has ended, run `python3 tools/verify_report.py report.txt` to compare every number
with the official archive.

## Expected-movement band («الحركة المتوقعة») — how it was built and tested
Model (in the SHARED block, `RANGE` / `rangeAt`): the size of the move over the next 15 / 60 minutes is
predicted from the average 5m candle range over the last 1h, 4h and 24h, plus a time-of-day effect in
New York time (30-min slots, weekday/weekend). The band is price × exp(±K·size).

Data: 90 USDT perpetuals, 5m candles from Binance's archive, Nov 2025 – Oct 2026.
Fitted on Nov–Apr only; tested by running the exact `rangeAt` from `index.html` on May–Oct
(1,512,020 forecasts per horizon, the whole path checked against both bounds):

| | inside the band | high not broken | low not broken | median band | per coin | per UTC hour |
|---|---|---|---|---|---|---|
| 15 min | 79.3% | 89.6% | 89.6% | ±0.67% | 76–83% | 75–85% |
| 60 min | 79.3% | 89.5% | 89.7% | ±1.37% | 75–84% | 72–83% |

A fixed band from the 24h average alone held only 51–56% of the time in the hottest tenth of
moments (last hour much faster than the day); this model stays at ~80% from calm to hot.
It says how far the price usually moves, not which way.

## 15-minute plan («خطة الـ 15 دقيقة»)
The card gives long and short from the live price with target and stop at ±D, D = 0.5 × the 15m band half-width
(median ±0.31–0.34%). It makes **no direction call**, because the one we built did not hold up:

A direction model (gradient-boosted trees over 32 inputs: price moves, RSI, EMAs, volume, taker buying, open interest,
global/top-trader ratios, time of day, Bitcoin — `tools/plan_lab`) predicted which level is touched first within 15 min.
Trained Apr–Jul 2026, tested Oct–Nov it looked calibrated (said 42% → 41%). On December 1–19, never seen
(`dec_eval.py`, 40 coins, every 5m close, 218,760 paper trades, side = the one it rated higher):

| | target first | stop first | neither | net per trade after fees | the opposite side |
|---|---|---|---|---|---|
| all | 34.4% | 34.2% | 31.4% | −0.089% | −0.090% |
| when it leaned clearly | 35.4% | 34.9% | 29.7% | −0.089% | −0.090% |
| when it leaned strongly | 34.3% | 37.2% | 28.5% | −0.102% | −0.076% |

Its side was no better than the opposite one, and its percentages were 2–5 points too confident. The model was removed
from the site; the card shows the measured odds for either side (≈34% target / 34% stop / 32% neither) and how much
of the target Binance fees take (0.07–0.10%).
