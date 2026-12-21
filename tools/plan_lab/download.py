"""Download the archive files used by the lab into ./raw (Binance public archive, data.binance.vision).
1m klines + funding (monthly) and 5m metrics (daily), Apr–Nov 2026, for the coins in coins.txt. ~10k files."""
import datetime, os, subprocess, concurrent.futures as cf
coins = open('coins.txt').read().split(); os.makedirs('raw', exist_ok=True)
B = 'https://data.binance.vision/data/futures/um/'; jobs = []
for c in coins:
    for m in ['2026-%02d' % k for k in range(4, 12)]:
        jobs += [(f'{B}monthly/klines/{c}/1m/{c}-1m-{m}.zip', f'raw/{c}-1m-{m}.zip'), (f'{B}monthly/fundingRate/{c}/{c}-fundingRate-{m}.zip', f'raw/{c}-fr-{m}.zip')]
    d = datetime.date(2026, 4, 1)
    while d <= datetime.date(2026, 11, 30):
        jobs.append((f'{B}daily/metrics/{c}/{c}-metrics-{d}.zip', f'raw/{c}-mx-{d}.zip')); d += datetime.timedelta(1)
def get(j):
    url, out = j
    if not os.path.exists(out): subprocess.run(['curl', '-s', '-f', '--retry', '3', '-o', out, url])
with cf.ThreadPoolExecutor(24) as ex: list(ex.map(get, jobs))
