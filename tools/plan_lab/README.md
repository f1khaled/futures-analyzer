# 15-minute plan lab

How the «خطة الـ 15 دقيقة» card was built and tested. Run from this folder (Python 3, numpy, lightgbm):

1. `python3 download.py` — Binance archive: 1m klines, funding, 5m metrics for 40 coins, Apr–Nov 2026.
2. `python3 build.py $(cat coins.txt)` — features at every closed 5m candle (`feat5`, the same definitions as
   `planFeatures` in `index.html`) and the next 20 one-minute candles.
3. `python3 race.py 0.5 small` — the model: entry 0–4 min after the 5m close, levels at ±0.5 × the site's 15m band;
   label = which level is touched first within 15 min (or neither; both in the same minute counts as neither).
   Train Apr–Jul, early stopping on Aug–Sep, test Oct–Nov.
4. `python3 calib.py`, `python3 lean.py` — calibration and trade results after fees on the test months.
5. `python3 export.py` — compact trees for `index.html`; `python3 plan_ref.py` — parity fixture for `tests/plan.test.mjs`.
