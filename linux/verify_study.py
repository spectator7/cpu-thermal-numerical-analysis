"""Independent comparisons against the original solver and per-trial summaries."""
from pathlib import Path
from xml.etree import ElementTree
from math import isclose
from model import load, mean

rows = load('schedule_validation.csv')
assert len(rows)==15
trials = {(r['block'],r['mode']):r for r in load('trials.csv')}
for r in rows:
    orig = trials[r['held'],r['mode']]
    for k,v in [('obs_peak','maxccd'),('obs_gap','gap'),('test_rate','rate')]:
        assert isclose(float(r[k]),float(orig[v]))
    train = [float(trials[i,r['mode']]['rate']) for i in '123' if i!=r['held']]
    assert isclose(float(r['train_rate']),mean(train))
    for k in ('gap','peak'):
        assert abs(float(r['rk_'+k])-float(r['exact_'+k]))<.01

choices = load('schedule_choices.csv')
assert len(choices)==60
for r in choices:
    fold = [x for x in rows if x['held']==r['held']]
    threshold = float(r['pct'])/100*max(float(x['train_rate']) for x in fold)
    eligible = [x for x in fold if float(x['train_rate'])>=threshold-1e-9]
    chosen = next(x for x in eligible if x['mode']==r['chosen'])
    field = r['model']+'_'+r['metric']
    assert round(float(chosen[field]),2)==min(round(float(x[field]),2) for x in eligible)
    assert int(r['rate_pass'])==int(float(chosen['test_rate'])>=threshold-1e-9)
    if r['pct']=='98' and r['metric']=='gap':
        assert r['chosen']==r['best']=='AB' and r['rate_pass']=='1'

methods = load('solver_comparison.csv')
assert len(methods)==24
for name,order in [('Euler','1'),('Heun','2'),('RK4','4')]:
    for key,source in [('error','convergence.csv'),('replay_error','integration.csv')]:
        original = [x for x in load(source) if x['order']==order]
        new = [x for x in methods if x['method']==name]
        for a,b in zip(original,new):
            assert isclose(float(a.get('error') or a['maxerror']),float(b[key]),rel_tol=1e-8,abs_tol=1e-11)
assert len(load('rate_profile.csv'))==12 and len(load('migration_scan.csv'))==32
page = Path('调度验证.html').read_text(encoding='utf-8')
for name in ('schedule_gap','solver_order','rate_loss','migration_gap'):
    svg = Path(name+'.svg').read_text(encoding='utf-8')
    assert ElementTree.fromstring(svg).tag.endswith('svg') and svg in page
print('Verified 15 trials, 60 decisions, solver comparisons and four SVG figures.')
