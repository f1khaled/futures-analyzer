import sys; sys.argv=['x','0.5','small']
exec(open('race.py').read().split("params = dict")[0])
m = lgb.Booster(model_file='race_0.5_small.txt')
def raw(sel): return m.predict(X[sel], raw_score=True)
Rv, Rt = raw(va), raw(te)
def sm(z): z = z - z.max(1, keepdims=True); e = np.exp(z); return e / e.sum(1, keepdims=True)
def ll(p, y): return -np.mean(np.log(np.clip(p[np.arange(len(y)), y], 1e-9, 1)))
best = min(((ll(sm(Rv / t), LAB[va]), t) for t in np.arange(1.0, 4.01, 0.1)))
TAU = best[1]; print('tau', TAU, 'valid ll', best[0], 'test ll raw', ll(sm(Rt), LAB[te]), 'test ll cal', ll(sm(Rt / TAU), LAB[te]))
P = sm(Rt / TAU); y = LAB[te]; Dd = A * H[te]; yt = YT[te]
gap = P[:, 0] - P[:, 1]
qs = np.quantile(gap, [0, .02, .1, .3, .5, .7, .9, .98, 1])
for a, b in zip(qs[:-1], qs[1:]):
    s = (gap >= a) & (gap <= b)
    print(f'  gap[{a:+.3f},{b:+.3f}] n={s.sum():6d} pred up/dn/nei={P[s,0].mean()*100:4.1f}/{P[s,1].mean()*100:4.1f}/{P[s,2].mean()*100:4.1f}  real={np.mean(y[s]==0)*100:4.1f}/{np.mean(y[s]==1)*100:4.1f}/{np.mean(y[s]==2)*100:4.1f}')
print('pred range up', np.percentile(P[:,0]*100,[0.1,1,50,99,99.9]).round(1), 'dn', np.percentile(P[:,1]*100,[0.1,1,50,99,99.9]).round(1))
# trade results per side, fees: market in 0.05, TP limit 0.02, SL/timeout market 0.05
def side(sgn):
    win = y == (0 if sgn > 0 else 1); loss = y == (1 if sgn > 0 else 0)
    g = np.where(win, Dd, np.where(loss, -Dd, sgn * yt)); fee = 0.0005 + np.where(win, 0.0002, 0.0005)
    return g - fee, win, loss
Ln, Lw, Ll = side(1); Sn, Sw, Sl = side(-1)
eL = (P[:, 0] - P[:, 1]) * Dd - (0.0005 + P[:, 0] * 0.0002 + (1 - P[:, 0]) * 0.0005)
eS = (P[:, 1] - P[:, 0]) * Dd - (0.0005 + P[:, 1] * 0.0002 + (1 - P[:, 1]) * 0.0005)
print('overall long net %.4f%% short net %.4f%%' % (Ln.mean()*100, Sn.mean()*100))
for thr in (0, -0.0002, -0.0004):
    s = eL > thr; t = eS > thr
    print(f' predicted net > {thr*100:.2f}%: long n={s.sum()} real net={Ln[s].mean()*100 if s.any() else float("nan"):+.3f}% win={Lw[s].mean()*100 if s.any() else 0:.1f}% | short n={t.sum()} real net={Sn[t].mean()*100 if t.any() else float("nan"):+.3f}% win={Sw[t].mean()*100 if t.any() else 0:.1f}%')
print('share of moments where better side predicted net>0: %.3f%%' % (np.mean(np.maximum(eL, eS) > 0) * 100))
# predicted vs real net by bins of predicted best-side net
best_e = np.maximum(eL, eS); best_real = np.where(eL >= eS, Ln, Sn)
qs = np.quantile(best_e, [0, .1, .5, .9, .99, 1])
for a, b in zip(qs[:-1], qs[1:]):
    s = (best_e >= a) & (best_e <= b); print(f'  best-side predicted net [{a*100:+.3f},{b*100:+.3f}]%  n={s.sum()} real={best_real[s].mean()*100:+.3f}%')
json.dump({'tau': float(TAU)}, open('calib.json', 'w'))
