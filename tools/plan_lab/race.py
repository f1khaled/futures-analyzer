"""Race model: within 15 min after entry, which level is touched first: +D (long target / short stop) or -D (short target / long stop), or neither.
D = A * half (half = site's rangeAt 15m half-width). Entry delay 0..4 min after the 5m close (random, seeded)."""
import glob, numpy as np, lightgbm as lgb, datetime as dt, sys, json
def ts(s): return int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
TR_END, VA_END = ts('2026-08-01'), ts('2026-10-01')
A = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
FSET = sys.argv[2] if len(sys.argv) > 2 else 'all'
rng = np.random.default_rng(7)
rows = [(f.split('/')[-1][:-4], np.load(f)) for f in sorted(glob.glob('feat/*.npz'))]
allbase = [k for k in rows[0][1].files if k not in ('T', 'c', 'y', 'ph', 'pl', 'pc')]
LIVE = ['half', 'r1', 'r3', 'r6', 'r12', 'r48', 'r288', 'tk1', 'tk3', 'tk12', 'vs1', 'vs12', 'rsi6_5', 'rsi14_5', 'rsi6_15', 'ema725', 'ema2599', 'cvs25',
        'pos24', 'pos4', 'wickU', 'wickL', 'body', 'volat', 'slot', 'lq24', 'oi1', 'oi4', 'tacc', 'tacc_d1', 'tpos', 'tpos_d1', 'tpos_d4', 'gls', 'gls_d1', 'gls_d4']
SMALL = ['slot','volat','cvs25','vs12','vs1','rsi6_5','r6','ema2599','r3','half','r1','r12','r48','r288','tk1','tk3','pos24','pos4','wickL','wickU','body','ema725','rsi6_15','gls_d1','tpos_d1','oi1']
base = allbase if FSET == 'all' else (LIVE if FSET == 'live' else SMALL)
BF = ['r1', 'r3', 'r12', 'r48', 'tk1', 'volat']
btc = dict(rows)['BTCUSDT']; bT = btc['T']
feats = base + ['b_' + k for k in BF]
X, H, T, C, LAB, YT = [], [], [], [], [], []
for ci, (c, d) in enumerate(rows):
    n = len(d['T'])
    j = np.minimum(np.searchsorted(bT, d['T']), len(bT) - 1); okb = bT[j] == d['T']
    cols = [d[k] for k in base] + [np.where(okb, btc[k][j], np.nan) for k in BF]
    X.append(np.column_stack(cols).astype(np.float32))
    delay = rng.integers(0, 5, n)
    pc, ph, pl = d['pc'], d['ph'], d['pl']
    entry = np.where(delay == 0, 0.0, pc[np.arange(n), np.maximum(delay - 1, 0)])
    idx = delay[:, None] + np.arange(15)[None, :]
    up = np.take_along_axis(ph, idx, 1) - entry[:, None]; dn = np.take_along_axis(pl, idx, 1) - entry[:, None]
    Dd = A * d['half']
    hu = up >= Dd[:, None]; hd = dn <= -Dd[:, None]
    fu = np.where(hu.any(1), hu.argmax(1), 99); fd = np.where(hd.any(1), hd.argmax(1), 99)
    lab = np.where(fu < fd, 0, np.where(fd < fu, 1, 2))  # same minute or none -> neither
    yt = pc[np.arange(n), delay + 14] - entry
    bad = ~np.isfinite(entry) | ~np.isfinite(up).all(1) | ~np.isfinite(dn).all(1)
    lab = np.where(bad, -1, lab)
    LAB.append(lab); YT.append(yt); H.append(d['half']); T.append(d['T']); C.append(np.full(n, ci))
X, H, T, C, LAB, YT = np.vstack(X), np.concatenate(H), np.concatenate(T), np.concatenate(C), np.concatenate(LAB), np.concatenate(YT)
ok = (LAB >= 0) & np.isfinite(H)
X, H, T, C, LAB, YT = X[ok], H[ok], T[ok], C[ok], LAB[ok], YT[ok]
tr, va, te = T < TR_END, (T >= TR_END) & (T < VA_END), T >= VA_END
print(f'A={A} fset={FSET} nfeat={len(feats)} class freq train', np.bincount(LAB[tr]) / tr.sum(), 'test', np.bincount(LAB[te]) / te.sum())
params = dict(objective='multiclass', num_class=3, learning_rate=(0.1 if FSET=='small' else 0.03), num_leaves=(7 if FSET=='small' else 15), min_data_in_leaf=5000, feature_fraction=0.7, bagging_fraction=0.7, bagging_freq=1, lambda_l2=20, verbose=-1, num_threads=4, max_bin=63)
m = lgb.train(params, lgb.Dataset(X[tr], LAB[tr]), (250 if FSET=='small' else 2000), valid_sets=[lgb.Dataset(X[va], LAB[va])], callbacks=[lgb.early_stopping(100, verbose=False)])
print('best iter', m.best_iteration)
imp = sorted(zip(m.feature_importance('gain'), feats), reverse=True); tot = sum(g for g, _ in imp)
print('top', [(f, round(g / tot * 100, 1)) for g, f in imp[:16]])
def ll(p, y): return -np.mean(np.log(np.clip(p[np.arange(len(y)), y], 1e-9, 1)))
for name, sel in (('valid', va), ('test', te)):
    P = m.predict(X[sel], num_iteration=m.best_iteration); y = LAB[sel]
    pri = np.bincount(LAB[tr], minlength=3) / tr.sum()
    print(f'== {name}: logloss model {ll(P, y):.5f} vs prior {ll(np.tile(pri, (len(y), 1)), y):.5f}')
    # calibration of P(up first) and of the gap (pu - pd)
    gap = P[:, 0] - P[:, 1]
    qs = np.quantile(gap, [0, .02, .1, .3, .5, .7, .9, .98, 1])
    for a, b in zip(qs[:-1], qs[1:]):
        s = (gap >= a) & (gap <= b)
        Dd = A * H[sel][s]
        # long trade: +D win, -D loss, else time exit
        lg = np.where(y[s] == 0, Dd, np.where(y[s] == 1, -Dd, YT[sel][s]))
        print(f'  gap[{a:+.3f},{b:+.3f}] n={s.sum():6d} pred up/dn/nei={P[s,0].mean()*100:4.1f}/{P[s,1].mean()*100:4.1f}/{P[s,2].mean()*100:4.1f}  real={np.mean(y[s]==0)*100:4.1f}/{np.mean(y[s]==1)*100:4.1f}/{np.mean(y[s]==2)*100:4.1f}  long gross={lg.mean()*100:+.3f}% predicted gross={np.mean(gap[s]*Dd)*100:+.3f}%')
    np.save(f'race_P_{name}_{A}_{FSET}.npy', P)
m.save_model(f'race_{A}_{FSET}.txt')
json.dump(feats, open(f'race_{A}_{FSET}.feats.json', 'w'))
