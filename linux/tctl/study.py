"""Tctl 模型的全部计算。只读取已有数据，不启动负载。在本目录运行 python3 study.py。"""
import itertools
import json
import random
from math import log2, sqrt
from pathlib import Path
from statistics import mean, stdev

from thermal import *
from model import load, save

STATIC = ('AA', 'BB', 'AB')
LIMITS = (60, 62, 64, 66, 68, 70)
LONGEST_REST = 6     # main.csv 每段之后休息 6 秒


def rms(e):
    return sqrt(mean(x * x for x in e))


def point(r):
    return float(r['sec']), float(r['Tctl']), LOADS[int(r['nA']), int(r['nB'])]


def supplement():
    """补充实验：10 轮 x 8 种策略，每 20 毫秒一点。只取任务开始后的 8 秒。"""
    out = []
    rows = load('../supplement/observations.csv')
    for _, g in itertools.groupby(rows, lambda r: (r['block'], r['position'])):
        g = list(g)
        out.append(dict(block=int(g[0]['block']), mode=g[0]['mode'], run=[point(r) for r in g[50:]]))
    return out


def crossing(run, limit):
    """实测首次达到 limit 的时间。8 秒内没达到则为 None。"""
    return next((t - run[0][0] for t, y, _ in run if y >= limit), None)


# ---------- 实验一：连续运行，逐轮留出 ----------

def continuous(segs, tau_down):
    """参数只由 AA、BB、AB 求出。这批数据没有冷却段，tau_down 取自另一批实验 main.csv。

    五种迁移策略完全不参与拟合，用来检验任务切换时的预测。
    """
    static = [s for s in segs if s['mode'] in STATIC]
    fitter = Fitter([s['run'] for s in static])
    rows, cross, curves = [], [], []
    for held in range(1, 11):
        use = [i for i, s in enumerate(static) if s['block'] != held]
        p = fitter.fit(use)
        same = p                                        # 不区分升降温的对照模型
        p = Params(p.tau_up, tau_down, p.E)
        # 对照一：每种放法的训练平均温度。对照二：按时刻平均的训练升温曲线。
        table = {m: mean(y for i in use if static[i]['mode'] == m for _, y, _ in static[i]['run'][1:])
                 for m in STATIC}
        shape = {m: [mean(c) for c in zip(*[[y for _, y, _ in static[i]['run']]
                                            for i in use if static[i]['mode'] == m])] for m in STATIC}
        for s in segs:
            if s['block'] != held:
                continue
            run, m = s['run'], s['mode']
            obs = [y for _, y, _ in run]
            pred = simulate(run, p)
            e = [a - b for a, b in zip(pred, obs)][1:]
            # 迁移策略在任一时刻处于 AA 或 BB，查表时按当时的放法取值
            look = [table[u] - y for (_, _, u), y in zip(run, obs[1:])]
            rows.append(dict(block=held, mode=m, fixed=int(m in STATIC), start=obs[0],
                             model_rmse=rms(e),
                             one_tau_rmse=rms([a - b for a, b in zip(simulate(run, same), obs)][1:]),
                             table_rmse=rms(look),
                             curve_rmse=rms([a - b for a, b in zip(shape[m], obs)][1:]) if m in STATIC else '',
                             model_peak=max(pred), obs_peak=max(obs)))
            if held == 8:
                curves += [dict(mode=m, sec=round(t - run[0][0], 2), obs=y, model=q, one_tau=w)
                           for (t, y, _), q, w in list(zip(run, pred, simulate(run, same)))[::5]]
            if m in STATIC:
                for L in LIMITS:
                    if obs[0] < L:
                        a, b = time_to_limit(obs[0], m, L, p), crossing(run, L)
                        a = None if a is not None and a > 8 else a
                        cross.append(dict(block=held, mode=m, limit=L, model='' if a is None else a,
                                          observed='' if b is None else b))
    save('validation.csv', rows)
    save('crossing.csv', cross)
    save('curves.csv', curves)
    p = fitter.fit()
    p = Params(p.tau_up, tau_down, p.E)
    # 以整轮为单位重抽样，观察参数随数据变化的范围
    rng = random.Random(20261219)
    boots = []
    for _ in range(500):
        blocks = [rng.randint(1, 10) for _ in range(10)]
        boots.append(fitter.fit([i for b in blocks for i, s in enumerate(static) if s['block'] == b]))
    return p, boots, mean(s['run'][0][1] for s in static)


def span(values):
    v = sorted(values)
    return v[round(.025 * (len(v) - 1))], v[round(.975 * (len(v) - 1))]


def limits(p, boots, T0):
    """从同一起始温度出发，各放法多久到达上限。"""
    rows = []
    for m in STATIC:
        for L in (64, 66, 68, 70, 72):
            t = time_to_limit(T0, m, L, p)
            b = [time_to_limit_exact(T0, m, L, q) for q in boots]
            # 到不了上限记为无穷大，参与排序
            lo, hi = span([float('inf') if x is None else x for x in b])
            rows.append(dict(mode=m, start=T0, limit=L, seconds='never' if t is None else t,
                             lo='never' if lo == float('inf') else lo, hi='never' if hi == float('inf') else hi,
                             reach_share=mean(x is not None for x in b)))
    save('limits.csv', rows)


# ---------- 实验二：运行 8 秒、停 6 秒，逐轮留出 ----------

def intermittent():
    raw = load('../main.csv')
    runs = [[point(r) for r in raw if r['block'] == str(k)] for k in (1, 2, 3)]
    modes = [[r for r in raw if r['block'] == str(k)] for k in (1, 2, 3)]
    # 三种规则：按升降温区分 tau（采用）、按有无任务区分、不区分
    fitters = {rule: Fitter(runs, rule) for rule in ('direction', 'idle', 'single')}
    rows, peaks, params, curves = [], [], [], []
    for held in range(3):
        use = [i for i in range(3) if i != held]
        fitted = {rule: f.fit(use) for rule, f in fitters.items()}
        p = fitted['direction']
        params.append(p)
        seen = {}
        for i in use:
            for (_, _, u), (_, y, _) in zip(runs[i], runs[i][1:]):
                seen.setdefault(u, []).append(y)
        run = runs[held]
        obs = [y for _, y, _ in run][1:]
        busy = [u != 'idle' for _, _, u in run[:-1]]
        preds = {rule: simulate(run, q)[1:] for rule, q in fitted.items()}
        preds['table'] = [mean(seen[u]) for _, _, u in run[:-1]]
        for name, z in preds.items():
            e = [a - b for a, b in zip(z, obs)]
            rows.append(dict(held=held + 1, model=name, rmse=rms(e),
                             work=rms([x for x, w in zip(e, busy) if w]),
                             rest=rms([x for x, w in zip(e, busy) if not w])))
        curves += [dict(held=held + 1, sec=t - run[0][0], obs=y, model=z, busy=int(u != 'idle'))
                   for (t, y, u), z in zip(run, simulate(run, p))]
        for i, r in enumerate(modes[held]):
            if r['cpu_list'] and float(r['phase']) == 0:
                peaks.append(dict(held=held + 1, mode=r['mode'], model=max(preds['direction'][i:i + 16]),
                                  observed=max(obs[i:i + 16])))
    save('intermittent.csv', rows)
    save('intermittent_peaks.csv', peaks)
    save('intermittent_curves.csv', curves)
    p = fitters['direction'].fit()
    # 同一任务序列上，数值解法相对解析解的误差，用来和模型误差比较
    ref = simulate(runs[2], p)
    save('replay.csv', [dict(method=name, h=.5 / n, error=max(abs(a - b) for a, b in
                                                            zip(simulate(runs[2], p, step, n), ref)))
                        for name, (step, _) in METHODS.items() for n in (1, 2, 4, 8)])
    return p, params


def schedule(p, folds):
    """做做停停：不同节奏的最高温度，以及不超温所需的最短休息。

    实测中最长只休息过 6 秒，更长的休息属于外推，status 记为 extrapolated，不应引用其数值。
    """
    grid = [dict(mode=m, on=on, off=off, share=on / (on + off), peak=cycle_peak(m, on, off, p)[0])
            for m in STATIC for on in (1, 2, 4, 8) for off in (1, 2, 3, 4, 5, 6)]
    save('cycles.csv', grid)
    rest = []
    for m in STATIC:
        for L in (66, 68, 70):
            for on in (1, 2, 4, 8):
                x = min_rest(m, on, L, p)
                others = [min_rest(m, on, L, q) for q in folds]
                worst = None if x is None or None in others else max([x] + others)
                status = ('extrapolated' if worst is None or worst > LONGEST_REST else
                          'not_needed' if worst == 0 else 'ok')
                rest.append(dict(mode=m, limit=L, on=on, status=status, rest='' if x is None else x,
                                 worst='' if worst is None else worst,
                                 share='' if x is None else on / (on + x)))
    save('rest.csv', rest)


# ---------- 实验三：数值解法和求根 ----------

def solvers(p, T0):
    """只看升温段。两个 tau 取成相同，方程是线性的，便于和理论阶数、稳定界限对照。"""
    p = Params(p.tau_up, p.tau_up, p.E)
    rows = []
    for name, (step, _) in METHODS.items():
        before = None
        for n in (4, 8, 16, 32, 64, 128):
            h, T, worst = 8 / n, T0, 0.
            for k in range(1, n + 1):
                T = step(T, 'AA', h, p)
                worst = max(worst, abs(T - exact(T0, 'AA', k * h, p)))
            rows.append(dict(method=name, h=h, error=worst, order=log2(before / worst) if before else ''))
            before = worst
    save('convergence.csv', rows)
    # 步长过大时是否失稳
    save('stability.csv', [dict(method=name, h=h, ratio=h / p.tau_up,
                                after60=abs(advance(T0, 'AA', 60, p, step, round(60 / h)) - exact(T0, 'AA', 60, p)))
                           for name, (step, _) in METHODS.items() for h in (1, 2, 3, 4)])
    rows = []
    for L in (64, 66, 68, 70, 72):
        g = lambda t: exact(T0, 'AA', t, p) - L
        dg = lambda t: slope(exact(T0, 'AA', t, p), 'AA', p)
        truth = time_to_limit_exact(T0, 'AA', L, p)
        a, na = bisect(g, 0., 20.)
        b, nb = newton(g, dg, 0.)
        rows.append(dict(limit=L, exact=truth, bisect_iter=na, bisect_error=abs(a - truth), newton_iter=nb,
                         newton_error=abs(b - truth), rk4_error=abs(time_to_limit(T0, 'AA', L, p) - truth)))
    save('roots.csv', rows)


# ---------- 换模型的依据：原双节点模型预测 Tccd 的误差来自哪里 ----------

def tccd_check(raw_supplement):
    """把原模型第三轮留出误差按“该芯粒当时有无任务”拆开，并统计启动瞬间的跳升。"""
    test = load('../main.csv')[408:]
    pred = [r for r in load('../predictions.csv') if r['dataset'] == 'test']
    assert len(test) == len(pred)
    rows = []
    for model in ('static', 'dual'):
        err = {'busy': [], 'idle': []}
        for before, now in zip(test, pred[1:]):
            for side, count in (('A', 'nA'), ('B', 'nB')):
                err['busy' if int(before[count]) else 'idle'].append(float(now[side]) - float(now[model + side]))
        total = err['busy'] + err['idle']
        for part, e in (('all', total), ('busy', err['busy']), ('idle', err['idle'])):
            rows.append(dict(item=model + '_' + part, n=len(e), value=rms(e),
                             share=sum(x * x for x in e) / sum(x * x for x in total)))
    for mode, channel in (('AA', 'Tccd1'), ('BB', 'Tccd2'), ('AA', 'Tctl'), ('BB', 'Tctl')):
        at = {k: mean(float(r[channel]) for r in raw_supplement if r['mode'] == mode and r['tick'] == k)
              for k in ('0', '1')}
        rows.append(dict(item=f'jump_{mode}_{channel}', n=10, value=at['1'] - at['0'], share=''))
    save('tccd_check.csv', rows)


def main():
    segs = supplement()
    tccd_check(load('../supplement/observations.csv'))
    q, folds = intermittent()
    schedule(q, folds)
    p, boots, T0 = continuous(segs, q.tau_down)
    limits(p, boots, T0)
    solvers(p, T0)
    info = dict(
        continuous=dict(tau_up=p.tau_up, tau_down=p.tau_down, E=p.E, start=T0,
                        tau_up_range=span([b.tau_up for b in boots]),
                        E_range={m: span([b.E[m] for b in boots]) for m in STATIC}),
        intermittent=dict(tau_up=q.tau_up, tau_down=q.tau_down, E=q.E,
                          folds=[dict(tau_up=f.tau_up, tau_down=f.tau_down, E=f.E) for f in folds]))
    Path('parameters.json').write_text(json.dumps(info, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
