import json, numpy as np, lightgbm as lgb, sys
sys.argv = ['x', '0.5', 'small']
m = lgb.Booster(model_file='race_0.5_small.txt')
feats = json.load(open('race_0.5_small.feats.json'))
tau = json.load(open('calib.json'))['tau']
dump = m.dump_model(num_iteration=m.best_iteration)
assert dump['num_class'] == 3
def g(x, p=7): return float(('%.' + str(p) + 'g') % x)
trees = []
mt_code = {'None': 0, 'Zero': 1, 'NaN': 2}
for ti in dump['tree_info']:
    nodes, leaves = [], []
    def walk(n):
        if 'leaf_value' in n:
            leaves.append(g(n['leaf_value'], 6)); return ~(len(leaves) - 1)
        assert n['decision_type'] == '<='
        idx = len(nodes); nodes.append(None)
        l = walk(n['left_child']); r = walk(n['right_child'])
        nodes[idx] = [n['split_feature'], float(n['threshold']), int(n['default_left']) + 2 * mt_code[n['missing_type']], l, r]
        return idx
    root = walk(ti['tree_structure'])
    flat = [x for nd in nodes for x in nd]
    trees.append([flat, leaves])
model = {'f': feats, 'tau': tau, 'A': 0.5, 'k': 3, 't': trees}
js = json.dumps(model, separators=(',', ':'))
open('plan_model.json', 'w').write(js)
print('trees', len(trees), 'bytes', len(js), 'missing types used', sorted({nd[2] for t in trees for nd in [t[0][i:i+5] for i in range(0, len(t[0]), 5)]}))
# evaluator parity fixture: random test rows incl. NaNs
exec(open('race.py').read().split("params = dict")[0])
rs = np.random.default_rng(3); idx = rs.choice(np.flatnonzero(te), 300, replace=False)
Xs = X[idx].astype(np.float64)
P = m.predict(Xs, num_iteration=m.best_iteration)
rows = [[None if not np.isfinite(v) else float(v) for v in r] for r in Xs]
json.dump({'X': rows, 'P': P.tolist()}, open('plan_eval_fixture.json', 'w'))
print('nan share in fixture', np.mean(~np.isfinite(Xs)))
