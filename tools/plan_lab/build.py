"""Build per-coin feature/outcome tables at every closed 5m candle.
Features use only data available at decision time T (5m close). Outcomes from 1m candles in (T, T+15m]."""
import sys, os, glob, zipfile, io, numpy as np, json
from zoneinfo import ZoneInfo
import datetime as dt

RAW = 'raw'; OUT = 'feat'; os.makedirs(OUT, exist_ok=True)
HTML = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'index.html'), encoding='utf8').read()
# pull RANGE[15] from the site so the size model is identical
import re
m = re.search(r"const RANGE = \{ 15: \{ b: \[([^\]]+)\], K: ([\d.]+), tod: \[([^\]]+)\]", HTML)
B15 = [float(x) for x in m.group(1).split(',')]; K15 = float(m.group(2)); TOD15 = np.array([float(x) for x in m.group(3).split(',')])

def read_zip_csv(path):
    with zipfile.ZipFile(path) as z:
        name = z.namelist()[0]
        data = z.read(name).decode()
    lines = data.strip().split('\n')
    if lines and not lines[0][:1].isdigit(): lines = lines[1:]
    return lines

def load_klines(c):
    rows = []
    for f in sorted(glob.glob(f'{RAW}/{c}-1m-*.zip')):
        for ln in read_zip_csv(f):
            a = ln.split(',')
            rows.append((int(a[0]), float(a[1]), float(a[2]), float(a[3]), float(a[4]), float(a[5]), float(a[7]), float(a[9])))
    if not rows: return None
    A = np.array(rows); A = A[np.argsort(A[:, 0])]
    _, u = np.unique(A[:, 0], return_index=True); A = A[u]
    return A  # t,o,h,l,c,v,qv,tb

def load_metrics(c):
    rows = []
    for f in sorted(glob.glob(f'{RAW}/{c}-mx-*.zip')):
        try: lines = read_zip_csv(f)
        except Exception: continue
        for ln in lines:
            a = ln.split(',')
            if len(a) < 8 or not a[0][:4].isdigit(): continue
            t = int(dt.datetime.fromisoformat(a[0]).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
            def fl(x):
                try: return float(x)
                except: return np.nan
            rows.append((t, fl(a[2]), fl(a[4]), fl(a[5]), fl(a[6]), fl(a[7])))
    if not rows: return None
    A = np.array(rows); A = A[np.argsort(A[:, 0])]
    _, u = np.unique(A[:, 0], return_index=True)
    return A[u]  # t, oi, tacc, tpos, gls, taker

def load_funding(c):
    rows = []
    for f in sorted(glob.glob(f'{RAW}/{c}-fr-*.zip')):
        for ln in read_zip_csv(f):
            a = ln.split(',')
            try: rows.append((int(a[0]), float(a[2])))
            except: pass
    if not rows: return None
    A = np.array(rows); return A[np.argsort(A[:, 0])]

def ema(v, n):
    o = np.full(len(v), np.nan)
    if len(v) < n: return o
    k = 2 / (n + 1); e = v[:n].mean(); o[n - 1] = e
    for i in range(n, len(v)): e = v[i] * k + e * (1 - k); o[i] = e
    return o

def rsi(c, n):
    o = np.full(len(c), np.nan); d = np.diff(c, prepend=c[0])
    g = np.where(d > 0, d, 0); l = np.where(d < 0, -d, 0)
    ag = g[1:n + 1].mean(); al = l[1:n + 1].mean()
    def f(a, b): return 50.0 if (a == 0 and b == 0) else (100.0 if b == 0 else 100 - 100 / (1 + a / b))
    o[n] = f(ag, al)
    for i in range(n + 1, len(c)):
        ag = (ag * (n - 1) + g[i]) / n; al = (al * (n - 1) + l[i]) / n; o[i] = f(ag, al)
    return o

NY = ZoneInfo('America/New_York')
def ny_slot(ms):
    d = dt.datetime.fromtimestamp(ms / 1000, NY)
    return d.hour * 2 + (1 if d.minute >= 30 else 0) + (48 if d.weekday() >= 5 else 0)

def asof(ts_arr, q):
    """index of last element with ts <= q (vectorised), -1 if none"""
    return np.searchsorted(ts_arr, q, side='right') - 1

def feat5(t5, o5, h5, l5, c5, v5, qv5, tb5, M, FR):
    n = len(t5)
    # continuity: index i has 288 contiguous candles behind it
    lr = np.log(h5 / l5)
    cs = np.r_[0, np.cumsum(lr)]
    def back_sum(arr_cs, w): r = np.full(n, np.nan); r[w - 1:] = arr_cs[w:] - arr_cs[:-w]; return r
    s1, s4, s24 = back_sum(cs, 12), back_sum(cs, 48), back_sum(cs, 288)
    contig = np.full(n, False); contig[287:] = (t5[287:] - t5[:-287]) == 287 * 300000
    T = t5 + 300000  # decision time (5m close)
    slots = np.array([ny_slot(x + 15 * 30000) for x in T])
    lg = lambda x: np.log(np.maximum(x, 1e-6))
    with np.errstate(all='ignore'):
        z = B15[0] + B15[1] * lg(s1 / 12) + B15[2] * lg(s4 / 48) + B15[3] * np.log(s24 / 288) + TOD15[slots]
    half = K15 * np.exp(z)
    # 15m candles (from 5m, aligned)
    g15 = t5 // 900000
    st15 = np.flatnonzero(np.r_[True, g15[1:] != g15[:-1]]); en15 = np.r_[st15[1:], n]
    ok15 = (en15 - st15) == 3
    c15 = c5[en15 - 1][ok15]; ct15 = (g15[st15][ok15] + 1) * 900000; h15 = np.maximum.reduceat(h5, st15)[ok15]; l15 = np.minimum.reduceat(l5, st15)[ok15]
    e7, e25, e99 = ema(c15, 7), ema(c15, 25), ema(c15, 99)
    r6_15 = rsi(c15, 6)
    tr15 = np.maximum(h15 - l15, np.abs(np.r_[np.nan, h15[1:] - c15[:-1]]))
    j15 = asof(ct15, T)  # last closed 15m candle
    r6_5, r14_5 = rsi(c5, 6), rsi(c5, 14)
    # volume/taker cumulative
    cv = np.r_[0, np.cumsum(v5)]; ctb = np.r_[0, np.cumsum(tb5)]; cq = np.r_[0, np.cumsum(qv5)]
    def wsum(cc, w): r = np.full(n, np.nan); r[w - 1:] = cc[w:] - cc[:-w]; return r
    v1, v3, v12, v288 = wsum(cv, 1), wsum(cv, 3), wsum(cv, 12), wsum(cv, 288)
    tb1, tb3, tb12 = wsum(ctb, 1), wsum(ctb, 3), wsum(ctb, 12)
    q288 = wsum(cq, 288)
    # rolling 24h hi/lo
    from numpy.lib.stride_tricks import sliding_window_view as swv
    H24 = np.full(n, np.nan); L24 = np.full(n, np.nan)
    H24[287:] = swv(h5, 288).max(1); L24[287:] = swv(l5, 288).min(1)
    H4 = np.full(n, np.nan); L4 = np.full(n, np.nan)
    H4[47:] = swv(h5, 48).max(1); L4[47:] = swv(l5, 48).min(1)
    def ret(w): r = np.full(n, np.nan); r[w:] = np.log(c5[w:] / c5[:-w]); return r
    F = {}
    F['half'] = half
    for w in (1, 3, 6, 12, 48, 288): F[f'r{w}'] = ret(w) / half
    F['tk1'] = tb1 / v1; F['tk3'] = tb3 / v3; F['tk12'] = tb12 / v12
    F['vs1'] = v1 / (v288 / 288); F['vs12'] = v12 / (v288 / 24)
    F['rsi6_5'] = r6_5; F['rsi14_5'] = r14_5
    F['rsi6_15'] = np.where(j15 >= 0, r6_15[np.maximum(j15, 0)], np.nan)
    e7j, e25j, e99j = [np.where(j15 >= 0, x[np.maximum(j15, 0)], np.nan) for x in (e7, e25, e99)]
    F['ema725'] = np.log(e7j / e25j) / half; F['ema2599'] = np.log(e25j / e99j) / half; F['cvs25'] = np.log(c5 / e25j) / half
    F['pos24'] = (c5 - L24) / (H24 - L24); F['pos4'] = (c5 - L4) / (H4 - L4)
    F['wickU'] = (h5 - np.maximum(o5, c5)) / (h5 - l5 + 1e-12); F['wickL'] = (np.minimum(o5, c5) - l5) / (h5 - l5 + 1e-12)
    F['body'] = (c5 - o5) / (h5 - l5 + 1e-12)
    F['volat'] = np.log((s1 / 12) / (s24 / 288))
    F['slot'] = slots.astype(float)
    F['lq24'] = np.log(q288 + 1)
    # funding: last settled rate at or before T
    if FR is not None:
        j = asof(FR[:, 0], T); F['fund'] = np.where(j >= 0, FR[np.maximum(j, 0), 1], np.nan)
    else: F['fund'] = np.full(n, np.nan)
    # metrics: conservative one period of lag (stamp <= T - 5m)
    if M is not None:
        mt = M[:, 0]
        def mv(col, lag=0):
            j = asof(mt, T - 300000 - lag)
            val = np.where(j >= 0, M[np.maximum(j, 0), col], np.nan)
            age = T - np.where(j >= 0, mt[np.maximum(j, 0)], 0)
            return np.where(age <= 15 * 60000 + lag, val, np.nan)
        oi0, oi1, oi4 = [np.where(x > 0, x, np.nan) for x in (mv(1), mv(1, 3600000), mv(1, 4 * 3600000))]
        F['oi1'] = np.log(oi0 / oi1); F['oi4'] = np.log(oi0 / oi4)
        for name, col in (('tacc', 2), ('tpos', 3), ('gls', 4)):
            x0 = mv(col); x1 = mv(col, 3600000); x4 = mv(col, 4 * 3600000)
            F[name] = np.log(x0); F[name + '_d1'] = np.log(x0 / x1); F[name + '_d4'] = np.log(x0 / x4)
        F['mtk'] = np.log(mv(5))
    else:
        for k in ('oi1', 'oi4', 'tacc', 'tacc_d1', 'tacc_d4', 'tpos', 'tpos_d1', 'tpos_d4', 'gls', 'gls_d1', 'gls_d4', 'mtk'): F[k] = np.full(n, np.nan)
    return F, T, contig, j15, half, n

def build(c):
    K = load_klines(c)
    if K is None or len(K) < 100000: return None
    t1 = K[:, 0].astype(np.int64)
    # 5m aggregation over complete groups only
    g = t1 // 300000
    starts = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
    ends = np.r_[starts[1:], len(g)]
    full = (ends - starts) == 5
    s, e = starts[full], ends[full]
    t5 = g[s] * 300000
    o5 = K[s, 1]; c5 = K[e - 1, 4]
    h5 = np.maximum.reduceat(K[:, 2], starts)[full]; l5 = np.minimum.reduceat(K[:, 3], starts)[full]
    v5 = np.add.reduceat(K[:, 5], starts)[full]; qv5 = np.add.reduceat(K[:, 6], starts)[full]; tb5 = np.add.reduceat(K[:, 7], starts)[full]
    F, T, contig, j15, half, n = feat5(t5, o5, h5, l5, c5, v5, qv5, tb5, load_metrics(c), load_funding(c))
    # outcomes from 1m candles in (T, T+15m]
    idx1 = np.searchsorted(t1, T)  # first 1m candle starting at T
    P = 20
    okf = (idx1 + P <= len(t1))
    okf[okf] &= (t1[np.minimum(idx1[okf] + P - 1, len(t1) - 1)] == T[okf] + (P - 1) * 60000)
    path_h = np.full((n, P), np.nan); path_l = np.full((n, P), np.nan); path_c = np.full((n, P), np.nan)
    ii = np.flatnonzero(okf)
    for k in range(P):
        path_h[ii, k] = K[idx1[ii] + k, 2]; path_l[ii, k] = K[idx1[ii] + k, 3]; path_c[ii, k] = K[idx1[ii] + k, 4]
    c_end = np.full(n, np.nan); c_end[ii] = K[idx1[ii] + 14, 4]
    valid = contig & okf & np.isfinite(half) & (j15 >= 100) & (np.arange(n) >= 300)
    keep = np.flatnonzero(valid)
    out = {k: v[keep].astype(np.float32) for k, v in F.items()}
    out['T'] = T[keep]; out['c'] = c5[keep]
    out['ph'] = (np.log(path_h[keep] / c5[keep, None])).astype(np.float32)
    out['pl'] = (np.log(path_l[keep] / c5[keep, None])).astype(np.float32)
    out['pc'] = (np.log(path_c[keep] / c5[keep, None])).astype(np.float32)
    out['y'] = (np.log(c_end[keep] / c5[keep])).astype(np.float32)
    np.savez_compressed(f'{OUT}/{c}.npz', **out)
    return len(keep)

if __name__ == '__main__':
    for c in sys.argv[1:]:
        try: print(c, build(c), flush=True)
        except Exception as ex: print(c, 'ERR', ex, flush=True)
