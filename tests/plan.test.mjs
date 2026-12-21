import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { loadShared, readKlines, readMetrics, FIX } from './helpers.mjs';

const S = loadShared();
const k5 = readKlines(['11', '12', '13'].map(d => `BTCUSDT-5m-2026-11-${d}.csv`));
// 15m candles over the same span as the 5m fixture, so EMA/RSI start from the same first candle as the lab's reference
const k15all = readKlines(['07', '08', '09', '10', '11', '12', '13'].map(d => `BTCUSDT-15m-2026-11-${d}.csv`));
const keep = k15all.t.map((t, j) => t >= k5.t[0] ? j : -1).filter(j => j >= 0);
const k15 = Object.fromEntries(Object.entries(k15all).map(([k, a]) => [k, keep.map(j => a[j])]));
const m = readMetrics(['11', '12', '13'].map(d => `BTCUSDT-metrics-2026-11-${d}.csv`));
const ref = JSON.parse(fs.readFileSync(path.join(FIX, 'plan-features-BTCUSDT-2026-11.json'), 'utf8'));
const cases = JSON.parse(fs.readFileSync(path.join(FIX, 'plan-model-cases.json'), 'utf8'));

test('plan inputs equal the ones the model was trained on (Python lab, same archive candles)', () => {
  assert.ok(ref.rows.length >= 30);
  for (const r of ref.rows) {
    assert.equal(k5.t[r.i] + 3e5, r.T);
    const f = S.planFeatures(k5, k15, m, r.i, k5, r.i);
    assert.ok(f, 'features at ' + r.i);
    S.PLAN.f.forEach((name, j) => {
      const want = r.x[name], got = f.x[j];
      if (want === null) assert.ok(Number.isNaN(got), `${name} @${r.i} should be missing`);
      else assert.ok(Math.abs(got - want) <= 1e-6 * Math.max(1, Math.abs(want)), `${name} @${r.i}: ${got} vs ${want}`);
    });
  }
});

test('tree evaluator reproduces LightGBM probabilities', () => {
  let worst = 0;
  cases.X.forEach((row, n) => {
    const p = S.planProbs(row.map(v => v === null ? NaN : v));
    assert.ok(Math.abs(p[0] + p[1] + p[2] - 1) < 1e-12);
    for (let c = 0; c < 3; c++) worst = Math.max(worst, Math.abs(p[c] - cases.P[n][c]));
  });
  assert.ok(worst < 2e-4, 'max probability difference ' + worst);   // model stored with 7-digit splits / 5-digit leaves
});

test('plan refuses short history and stays in a sane range', () => {
  const short = Object.fromEntries(Object.entries(k5).map(([k, a]) => [k, a.slice(0, 200)]));
  assert.equal(S.planAt(short, k15, m, short), null);
  const p = S.planAt(k5, k15, m, k5);
  assert.ok(p && p.btc && p.D > 0 && p.D < 0.05);
  for (const v of p.P) assert.ok(v > 0.05 && v < 0.7);
  const noMetrics = S.planAt(k5, k15, { oi: [], gls: [], tpos: [] }, null);   // optional data missing → still a plan
  assert.ok(noMetrics && !noMetrics.btc);
});
