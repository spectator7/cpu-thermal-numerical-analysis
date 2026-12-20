"""独立核验。在本目录运行 python3 verify.py，任何一项不成立都会报错退出。"""
import json
from pathlib import Path
from statistics import mean
from xml.etree import ElementTree

from study import STATIC, point
from thermal import *
from model import load

info = json.loads(Path('parameters.json').read_text(encoding='utf-8'))
q = Params(info['intermittent']['tau_up'], info['intermittent']['tau_down'], info['intermittent']['E'])
raw = load('../main.csv')
runs = [[point(r) for r in raw if r['block'] == str(k)] for k in (1, 2, 3)]

# 1. 拟合程序：用已知参数造数据，应当能找回这些参数
truth = Params(1.5, 8., {'idle': 40., 'A': 70., 'B': 66., 'AA': 74., 'BB': 67., 'AB': 72.})
fake = []
for run in runs:
    path = simulate(run, truth)
    fake.append([(t, y, u) for (t, _, u), y in zip(run, path)])
found = Fitter(fake).fit()
assert abs(found.tau_up / truth.tau_up - 1) < .003 and abs(found.tau_down / truth.tau_down - 1) < .003
assert max(abs(found.E[u] - truth.E[u]) for u in truth.E) < .1
print('拟合程序能从人造数据中找回已知参数。')

# 2. 数值解法：观测阶接近理论阶，RK4 误差远小于模型误差
conv = load('convergence.csv')
for name, (_, order) in METHODS.items():
    last = [r for r in conv if r['method'] == name][-1]
    assert abs(float(last['order']) - order) < .1
small = next(float(r['error']) for r in load('replay.csv') if r['method'] == 'RK4' and r['h'] == '0.125')
assert small < 1e-4
print('四种方法的观测收敛阶与理论一致。')

# 3. 求根：两种方法与解析公式一致
for r in load('roots.csv'):
    assert max(float(r[k]) for k in ('bisect_error', 'newton_error', 'rk4_error')) < 1e-6

# 4. 做做停停：RK4 逐轮推进与解析周期解一致，最短休息恰好落在上限
for r in load('cycles.csv'):
    assert abs(float(r['peak']) - cycle_peak_exact(r['mode'], float(r['on']), float(r['off']), q)) < 1e-3
for r in load('rest.csv'):
    if r['status'] == 'ok':
        assert abs(cycle_peak_exact(r['mode'], float(r['on']), float(r['rest']), q) - float(r['limit'])) < 1e-4
        assert float(r['worst']) <= 6
print('求根与周期计算同解析解一致。')

# 5. 预测能力：在留出数据上胜过查表
val = load('validation.csv')
assert len(val) == 80 and len({(r['block'], r['mode']) for r in val}) == 80


def avg(key, fixed):
    return mean(float(r[key]) for r in val if r['fixed'] == fixed)


assert avg('model_rmse', '1') < avg('curve_rmse', '1') < avg('table_rmse', '1')
assert avg('model_rmse', '0') < avg('one_tau_rmse', '0') < avg('table_rmse', '0')
inter = load('intermittent.csv')
score = {m: mean(float(r['rmse']) for r in inter if r['model'] == m) for m in ('direction', 'idle', 'single', 'table')}
assert score['direction'] == min(score.values())
print('固定放法 RMSE %.2f，查表 %.2f。' % (avg('model_rmse', '1'), avg('table_rmse', '1')))
print('来回搬   RMSE %.2f，不区分升降温 %.2f，查表 %.2f。'
      % tuple(avg(k, '0') for k in ('model_rmse', 'one_tau_rmse', 'table_rmse')))
print('运行/休息 RMSE %.2f，查表 %.2f。' % (score['direction'], score['table']))

for name in ('heating', 'switching', 'intermittent', 'convergence', 'crossing', 'cycles'):
    ElementTree.parse(name + '.svg')
print('全部核验通过。')
