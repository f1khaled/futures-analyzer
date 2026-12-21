import glob, json, numpy as np, lightgbm as lgb, datetime as dt
m = lgb.Booster(model_file='../race_0.5_small.txt'); feats = json.load(open('../race_0.5_small.feats.json'))
A = 0.5; D0 = int(dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
rng = np.random.default_rng(11)
b = dict(np.load('feat/BTCUSDT.npz'))
rows = []
for f in sorted(glob.glob('feat/*.npz')):
    c = f.split('/')[-1][:-4]; d = dict(np.load(f))
    sel = np.flatnonzero(d['T'] >= D0); n = len(sel)
    j = np.searchsorted(b['T'], d['T'][sel]); j = np.minimum(j, len(b['T']) - 1); okb = b['T'][j] == d['T'][sel]
    X = np.column_stack([np.where(okb, b[k[2:]][j], np.nan) if k.startswith('b_') else d[k][sel] for k in feats]).astype(np.float64)
    P = m.predict(X, num_iteration=m.best_iteration)
    delay = rng.integers(0, 5, n); pc, ph, pl = d['pc'][sel], d['ph'][sel], d['pl'][sel]
    entry = np.where(delay == 0, 0.0, pc[np.arange(n), np.maximum(delay - 1, 0)])
    idx = delay[:, None] + np.arange(15)[None, :]
    up = np.take_along_axis(ph, idx, 1) - entry[:, None]; dn = np.take_along_axis(pl, idx, 1) - entry[:, None]
    Dd = A * d['half'][sel]
    hu = up >= Dd[:, None]; hd = dn <= -Dd[:, None]
    fu = np.where(hu.any(1), hu.argmax(1), 99); fd = np.where(hd.any(1), hd.argmax(1), 99)
    lab = np.where(fu < fd, 0, np.where(fd < fu, 1, 2))
    yt = pc[np.arange(n), delay + 14] - entry
    ok = np.isfinite(entry) & np.isfinite(up).all(1) & np.isfinite(dn).all(1) & np.isfinite(Dd)
    for k in np.flatnonzero(ok):
        rows.append((c, d['T'][sel][k], P[k, 0], P[k, 1], P[k, 2], lab[k], Dd[k], yt[k]))
c_, T_, pu, pd, pn, lab, Dd, yt = map(np.array, zip(*rows))
side = np.where(pu >= pd, 1, -1)
win = np.where(side > 0, lab == 0, lab == 1); loss = np.where(side > 0, lab == 1, lab == 0); tout = lab == 2
gross = np.where(win, Dd, np.where(loss, -Dd, side * yt)); fee = 0.0005 + np.where(win, 0.0002, 0.0005); net = gross - fee
# baseline: the other side
win2 = np.where(side > 0, lab == 1, lab == 0); loss2 = np.where(side > 0, lab == 0, lab == 1)
net2 = np.where(win2, Dd, np.where(loss2, -Dd, -side * yt)) - 0.0005 - np.where(win2, 0.0002, 0.0005)
gap = pu - pd
R = {}
def summ(name, s):
    R[name] = dict(n=int(s.sum()), win=float(win[s].mean()*100), loss=float(loss[s].mean()*100), tout=float(tout[s].mean()*100), net=float(net[s].mean()*100),
                   net_other=float(net2[s].mean()*100), pred_side=float(np.where(side>0,pu,pd)[s].mean()*100), sum_net=float(net[s].sum()*100), dist=float(np.median(Dd[s])*100))
    r = R[name]; print(f"{name:28s} n={r['n']:7d} target {r['win']:5.1f}% stop {r['loss']:5.1f}% neither {r['tout']:5.1f}% | tool said {r['pred_side']:5.1f}% | net/trade {r['net']:+.3f}% (other side {r['net_other']:+.3f}%) dist {r['dist']:.2f}%")
allm = np.ones(len(net), bool)
summ('ALL', allm)
summ('متقاربة |gap|<0.08', np.abs(gap) < 0.08)
summ('تميل gap>=0.08', np.abs(gap) >= 0.08)
summ('تميل بقوة |gap|>=0.12', np.abs(gap) >= 0.12)
summ('تميل للونق', gap >= 0.08)
summ('تميل للشورت', gap <= -0.08)
# calibration
print('\ncalibration (side taken):')
ps = np.where(side > 0, pu, pd)
for a, bb in ((0, .33), (.33, .37), (.37, .42), (.42, 1)):
    s = (ps >= a) & (ps < bb); print(f'  tool said {a*100:.0f}-{bb*100:.0f}%: n={s.sum()} said {ps[s].mean()*100:.1f}% happened {win[s].mean()*100:.1f}%')
print('\nper coin (net/trade, target%):')
pc_ = []
for c in sorted(set(c_)):
    s = c_ == c; pc_.append((net[s].mean()*100, c, win[s].mean()*100, loss[s].mean()*100, s.sum()))
for x in sorted(pc_, reverse=True): print(f'  {x[1]:14s} net {x[0]:+.3f}%  target {x[2]:.1f}% stop {x[3]:.1f}%  n={x[4]}')
print('\nper day (net/trade):')
day = (T_ - D0) // 86400000
for k in range(int(day.max()) + 1):
    s = day == k; print(f'  Dec {k+1:2d}: n={s.sum()} target {win[s].mean()*100:.1f}% stop {loss[s].mean()*100:.1f}% net {net[s].mean()*100:+.3f}%')
R['per_coin'] = [(x[1], x[0], x[2], x[3], int(x[4])) for x in sorted(pc_, reverse=True)]
json.dump(R, open('dec_results.json', 'w'), ensure_ascii=False, indent=1)
