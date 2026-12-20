"""Tctl 一阶热响应模型：方程、数值解法、参数拟合、求根。只用标准库。

模型    dT/dt = (E[u] - T) / tau
  T       控制温度 Tctl（℃）
  u       当前任务放法：idle 空闲，A/B 单进程，AA/BB/AB 双进程
  E[u]    一直保持放法 u 时最终趋近的温度（℃）
  tau     时间常数（秒）。温度低于 E[u]（正在升温）时取 tau_up，高于时取 tau_down
"""
import sys
from functools import lru_cache
from math import exp, log
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from model import solve  # 仓库已有的列主元消元

LOADS = {(0, 0): 'idle', (1, 0): 'A', (0, 1): 'B', (2, 0): 'AA', (0, 2): 'BB', (1, 1): 'AB'}


class Params:
    def __init__(self, tau_up, tau_down, E):
        self.tau_up, self.tau_down, self.E = tau_up, tau_down, E

    def tau(self, T, u):
        return self.tau_up if T < self.E[u] else self.tau_down


# ---------- 1. 方程和解析解 ----------

def slope(T, u, p):
    """方程右端：此刻温度变化有多快（℃/秒）。"""
    return (p.E[u] - T) / p.tau(T, u)


def exact(T, u, h, p):
    """放法不变时，h 秒后的准确温度。用作检验数值解法的标准答案。

    温度只会趋近 E[u]，不会越过它，所以这段时间里 tau 不变。
    """
    return p.E[u] + (T - p.E[u]) * exp(-h / p.tau(T, u))


# ---------- 2. 数值解法：都只走一步 ----------

def euler(T, u, h, p):
    return T + h * slope(T, u, p)


def heun(T, u, h, p):
    k1 = slope(T, u, p)
    k2 = slope(T + h * k1, u, p)
    return T + h * (k1 + k2) / 2


def rk4(T, u, h, p):
    k1 = slope(T, u, p)
    k2 = slope(T + h * k1 / 2, u, p)
    k3 = slope(T + h * k2 / 2, u, p)
    k4 = slope(T + h * k3, u, p)
    return T + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6


def backward_euler(T, u, h, p):
    """隐式 Euler：解 X = T + h*slope(X)。X 与 T 在 E[u] 同侧，可直接解出。"""
    w = h / p.tau(T, u)
    return (T + w * p.E[u]) / (1 + w)


METHODS = {'Euler': (euler, 1), 'BE': (backward_euler, 1), 'Heun': (heun, 2), 'RK4': (rk4, 4)}


def advance(T, u, duration, p, step=rk4, n=1):
    """把 duration 分成 n 小步，逐步往后算。"""
    for _ in range(n):
        T = step(T, u, duration / n, p)
    return T


def simulate(run, p, step=exact, n=1):
    """run 是 [(时刻, 实测温度, 放法), ...]。只用第一个实测温度，之后全靠计算。"""
    T = run[0][1]
    path = [T]
    for (t0, _, u), (t1, _, _) in zip(run, run[1:]):
        T = advance(T, u, t1 - t0, p, step, n)
        path.append(T)
    return path


# ---------- 3. 最小二乘拟合 ----------
# 如果已知每个时间间隔是升温还是降温，并固定两个 tau，预测温度对各个 E[u] 就是线性的，
# 可由正规方程直接解出。于是分两层迭代：
#   内层  固定升降方向，搜索 tau，同时解出 E；
#   外层  用新参数重新模拟，更新升降方向，直到方向不再变化。
# tau 取在对数格点 exp(0.002*i) 上，分辨率 0.2%。

def lattice(i):
    return exp(0.002 * i)


class Fitter:
    def __init__(self, runs, rule='direction'):
        """rule 决定哪些间隔用 tau_down：
        direction 正在降温的间隔；idle 空闲的间隔；single 不区分，只用一个 tau。
        """
        self.runs, self.rule = runs, rule
        self.moments = lru_cache(None)(self._moments)

    def _moments(self, r, down, i, j):
        """第 r 段数据对正规方程的贡献。down[k] 表示第 k 个间隔是否降温。"""
        run = self.runs[r]
        names = sorted({u for _, _, u in run[:-1]})
        col = {u: k for k, u in enumerate(names)}
        tau_up, tau_down = lattice(i), lattice(j)
        m = len(names)
        M = [[0.] * m for _ in range(m)]
        rhs = [0.] * m
        ss = 0.
        base = run[0][1]     # 初始温度留下的影响
        c = [0.] * m         # 各 E[u] 的系数
        for (t0, _, u), (t1, y, _), falling in zip(run, run[1:], down):
            q = exp((t0 - t1) / (tau_down if falling else tau_up))
            base *= q
            c = [q * x for x in c]
            c[col[u]] += 1 - q
            d = y - base
            ss += d * d
            for a in range(m):
                rhs[a] += c[a] * d
                for b in range(m):
                    M[a][b] += c[a] * c[b]
        return names, M, rhs, ss

    def loss(self, use, down, i, j):
        parts = [self.moments(r, down[r], i, j) for r in use]
        names = sorted({u for p in parts for u in p[0]})
        pos = {u: k for k, u in enumerate(names)}
        M = [[0.] * len(names) for _ in names]
        rhs = [0.] * len(names)
        ss = 0.
        for sub, m, d, s in parts:
            ss += s
            for a, u in enumerate(sub):
                rhs[pos[u]] += d[a]
                for b, v in enumerate(sub):
                    M[pos[u]][pos[v]] += m[a][b]
        E = solve(M, rhs)
        return ss - sum(x * y for x, y in zip(E, rhs)), dict(zip(names, E))

    def inner(self, use, down):
        """升降方向固定时的最优参数。先粗搜，再逐级缩小步长。"""
        both = any(any(down[r]) for r in use)     # 没有降温数据就无法求 tau_down

        def value(ij):
            return self.loss(use, down, *ij)[0]

        coarse = range(-300, 1400, 128)      # 约 0.55 到 14 秒，细搜可以越出此范围
        best = min([(i, j) for i in coarse for j in coarse] if both else [(i, i) for i in coarse], key=value)
        for step in (64, 16, 4, 1):
            while True:
                i, j = best
                near = [(i + a * step, j + b * step) for a in (-1, 0, 1)
                        for b in ((-1, 0, 1) if both else (a,))]
                new = min(near, key=value)
                if value(new) >= value(best):
                    break
                best = new
        return Params(lattice(best[0]), lattice(best[1]), self.loss(use, down, *best)[1])

    def fit(self, use=None):
        """use 是参与拟合的段号，可重复（用于重抽样）。"""
        use = list(range(len(self.runs)) if use is None else use)
        down = {r: tuple(u == 'idle' and self.rule != 'single' for _, _, u in self.runs[r][:-1]) for r in use}
        p = self.inner(use, down)
        if self.rule != 'direction':
            return p
        for _ in range(30):
            new = {r: tuple(T > p.E[u] for T, (_, _, u) in zip(simulate(self.runs[r], p), self.runs[r][:-1]))
                   for r in down}
            if new == down:
                return p
            down, p = new, self.inner(use, new)
        raise ValueError('升降方向未收敛')


# ---------- 4. 求根：多久到达温度上限 ----------

def bisect(g, lo, hi, tol=1e-8):
    """二分法。要求 g(lo) 与 g(hi) 异号。返回（根，迭代次数）。"""
    assert g(lo) <= 0 <= g(hi)
    k = 0
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if g(mid) < 0:
            lo = mid
        else:
            hi = mid
        k += 1
    return (lo + hi) / 2, k


def newton(g, dg, x, tol=1e-8, limit=50):
    """Newton 法。返回（根，迭代次数）。"""
    for k in range(1, limit + 1):
        dx = g(x) / dg(x)
        x -= dx
        if abs(dx) < tol:
            return x, k
    raise ValueError('Newton 未收敛')


def time_to_limit(T0, u, limit, p, h=0.05, horizon=60.):
    """RK4 一步步算，找到越过上限的那一步，再在该步内二分。到不了则返回 None。"""
    if T0 >= limit:
        return 0.
    T, n = T0, 0
    while n * h < horizon:
        new = rk4(T, u, h, p)
        if new >= limit:
            s, _ = bisect(lambda s: rk4(T, u, s, p) - limit, 0., h)
            return n * h + s
        T, n = new, n + 1
    return None


def time_to_limit_exact(T0, u, limit, p):
    if T0 >= limit:
        return 0.
    if p.E[u] <= limit:
        return None
    return p.tau_up * log((p.E[u] - T0) / (p.E[u] - limit))


# ---------- 5. 做做停停 ----------

def cycle_peak(u, on, off, p, h=0.05, tol=1e-6):
    """反复“运行 on 秒、休息 off 秒”，用 RK4 算到每轮最高温度不再变化。"""
    non, noff = max(1, round(on / h)), max(1, round(off / h))
    T, last = p.E['idle'], None
    for k in range(1, 1000):
        peak = advance(T, u, on, p, rk4, non)
        if last is not None and abs(peak - last) < tol:
            return peak, k
        T, last = advance(peak, 'idle', off, p, rk4, noff), peak
    raise ValueError('未达到周期稳定')


def cycle_peak_exact(u, on, off, p):
    a, b = exp(-on / p.tau_up), exp(-off / p.tau_down)
    return (p.E[u] * (1 - a) + a * p.E['idle'] * (1 - b)) / (1 - a * b)


def min_rest(u, on, limit, p, longest=60.):
    """每次运行 on 秒，要让最高温度不超过 limit，至少休息几秒（二分求根）。"""
    if p.E[u] <= limit:
        return 0.
    g = lambda off: limit - cycle_peak_exact(u, on, off, p)
    if g(longest) < 0:
        return None
    return bisect(g, 0., longest, 1e-6)[0]
