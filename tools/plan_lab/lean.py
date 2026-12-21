exec(open('calib.py').read().split("print('overall")[0].replace("print(f'  gap[", "0 and print(f'  gap["))
for thr in (0.04, 0.06, 0.08, 0.10):
    L = gap >= thr; S = gap <= -thr; sel = L | S
    win = np.where(L, y == 0, y == 1)[sel]; loss = np.where(L, y == 1, y == 0)[sel]
    net = np.where(L, Ln, Sn)[sel]
    print(f'lean |gap|>={thr}: share {sel.mean()*100:.1f}%  target-first {win.mean()*100:.1f}%  stop-first {loss.mean()*100:.1f}%  neither {(1-win.mean()-loss.mean())*100:.1f}%  net {net.mean()*100:+.3f}%  (long n={L.sum()}, short n={S.sum()})')
print('all moments: long target-first %.1f%%, short target-first %.1f%%, neither %.1f%%' % (np.mean(y==0)*100, np.mean(y==1)*100, np.mean(y==2)*100))
print('median D %.3f%%' % (np.median(Dd)*100))
