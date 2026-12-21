"""Reference features (same code as training) from the repo's archive fixtures, for the JS parity test."""
import numpy as np, json, datetime as dt, sys, os
sys.argv = ['x']
import importlib.util
spec = importlib.util.spec_from_file_location('build', 'build.py'); B = importlib.util.module_from_spec(spec); spec.loader.exec_module(B)
FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tests', 'fixtures') + '/'
rows = []
for d in ('11', '12', '13'):
    for ln in open(FIX + f'BTCUSDT-5m-2026-11-{d}.csv'):
        a = ln.strip().split(',')
        if a[0].isdigit(): rows.append([float(x) for x in (a[0], a[1], a[2], a[3], a[4], a[5], a[7], a[9])])
K = np.array(rows); K = K[np.argsort(K[:, 0])]
mrows = []
for d in ('11', '12', '13'):
    for ln in open(FIX + f'BTCUSDT-metrics-2026-11-{d}.csv'):
        a = ln.strip().split(',')
        if len(a) < 8 or not a[0][:4].isdigit(): continue
        t = int(dt.datetime.fromisoformat(a[0]).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
        mrows.append((t, float(a[2]), float(a[4]), float(a[5]), float(a[6]), float(a[7])))
M = np.array(sorted(mrows))
t5 = K[:, 0].astype(np.int64)
F, T, contig, j15, half, n = B.feat5(t5, K[:, 1], K[:, 2], K[:, 3], K[:, 4], K[:, 5], K[:, 6], K[:, 7], M, None)
feats = json.load(open('race_0.5_small.feats.json'))
valid = np.flatnonzero(contig & np.isfinite(half) & (j15 >= 100) & (np.arange(n) >= 300))
out = []
for i in valid[::7]:
    v = {}
    for f in feats:
        src = f[2:] if f.startswith('b_') else f
        x = float(F[src][i]); v[f] = None if not np.isfinite(x) else x
    out.append({'i': int(i), 'T': int(T[i]), 'x': v})
json.dump({'note': 'features from tools/plan_lab/build.py feat5() on BTCUSDT 5m + metrics fixtures 2026-11-11..13; BTC is its own b_* context', 'rows': out}, open('plan_features_fixture.json', 'w'), indent=0)
print(len(out), 'rows; nan counts', {f: sum(r['x'][f] is None for r in out) for f in feats if any(r['x'][f] is None for r in out)})
