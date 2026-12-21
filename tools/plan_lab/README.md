# 15-minute plan lab

The direction model that was tested for the «خطة الـ 15 دقيقة» card — and removed after it failed on December data
(see `tests/README.md`). Kept so the result can be reproduced. Run from this folder (Python 3, numpy, lightgbm):

1. `python3 download.py` — Binance archive: 1m klines, funding, 5m metrics for 40 coins, Apr–Nov 2026.
2. `python3 build.py $(cat coins.txt)` — features at every closed 5m candle (`feat5`, the same definitions as
   `planFeatures` in `index.html`) and the next 20 one-minute candles.
3. `python3 race.py 0.5 small` — the model: entry 0–4 min after the 5m close, levels at ±0.5 × the site's 15m band;
   label = which level is touched first within 15 min (or neither; both in the same minute counts as neither).
   Train Apr–Jul, early stopping on Aug–Sep, test Oct–Nov.
4. `python3 calib.py`, `python3 lean.py` — calibration and trade results after fees on the test months.
5. `dec_eval.py` (run in a folder with December data built by `build.py`) — paper trades at every 5m close, Dec 1–19.
   `export.py` / `plan_ref.py` exported the trees and parity fixtures while the model was on the site.
