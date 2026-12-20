"""由 study.py 的结果表生成报告插图（SVG）。在本目录运行 python3 figures.py。"""
import json
from math import log10
from pathlib import Path

from thermal import *
from model import load

COLOR = {'AA': '#257de0', 'BB': '#00b894', 'AB': '#f47230'}   # 同一放法在各图中颜色不变
NAME = {'AA': 'AA（都在 A）', 'BB': 'BB（都在 B）', 'AB': 'AB（各放一个）'}
INK, SOFT, GRID = '#191919', '#666666', '#e3e3e3'


class Plot:
    def __init__(self, x, y, xlabel, ylabel, w=760, h=420, logx=False, logy=False):
        self.x, self.y, self.w, self.h = x, y, w, h
        self.logx, self.logy = logx, logy
        self.left, self.right, self.top, self.bottom = 74, 24, 44, 56
        self.out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
                    f'font-family="Songti SC, SimSun, Noto Serif CJK SC, serif" font-size="15" fill="{INK}">',
                    f'<rect width="{w}" height="{h}" fill="#ffffff"/>']
        self.text((self.left + w - self.right) / 2, h - 12, xlabel, 'middle')
        mid = (self.top + h - self.bottom) / 2
        self.out.append(f'<text x="18" y="{mid}" text-anchor="middle" transform="rotate(-90 18 {mid})">{ylabel}</text>')

    def X(self, v):
        a, b = self.x
        f = (log10(v / a) / log10(b / a)) if self.logx else (v - a) / (b - a)
        return self.left + f * (self.w - self.left - self.right)

    def Y(self, v):
        a, b = self.y
        f = (log10(v / a) / log10(b / a)) if self.logy else (v - a) / (b - a)
        return self.h - self.bottom - f * (self.h - self.top - self.bottom)

    def text(self, x, y, s, anchor='start', fill=INK, size=15):
        self.out.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" fill="{fill}" font-size="{size}">{s}</text>')

    def grid(self, xs, ys, xf=str, yf=str):
        for v in ys:
            self.out.append(f'<path d="M{self.left} {self.Y(v):.1f}H{self.w - self.right}" stroke="{GRID}"/>')
            self.text(self.left - 8, self.Y(v) + 5, yf(v), 'end', SOFT, 13)
        for v in xs:
            self.text(self.X(v), self.h - self.bottom + 20, xf(v), 'middle', SOFT, 13)

    def line(self, pts, color, width=2, dash=''):
        d = 'M' + 'L'.join(f'{self.X(a):.1f} {self.Y(b):.1f}' for a, b in pts)
        self.out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"'
                        + (f' stroke-dasharray="{dash}"' if dash else '') + '/>')

    def dots(self, pts, color, r=4, ring=1.5):
        for a, b in pts:
            self.out.append(f'<circle cx="{self.X(a):.1f}" cy="{self.Y(b):.1f}" r="{r}" fill="{color}" '
                            f'stroke="#ffffff" stroke-width="{ring}"/>')

    def limit(self, v, label):
        self.line([(self.x[0], v), (self.x[1], v)], SOFT, 1.5, '6 4')
        self.text(self.w - self.right, self.Y(v) - 6, label, 'end', SOFT, 13)

    def legend(self, items, x=None):
        """items: [(文字, 颜色, 'line' 或 'dot'), ...]，排在图上方。"""
        x = x or self.left
        for label, color, kind in items:
            if kind == 'line':
                self.out.append(f'<path d="M{x} 20h22" stroke="{color}" stroke-width="2.5"/>')
            else:
                self.out.append(f'<circle cx="{x + 11}" cy="20" r="4" fill="{color}"/>')
            self.text(x + 28, 25, label, size=14)
            x += 46 + sum(14 if ord(c) > 255 else 7.6 for c in label)

    def save(self, name):
        Path(name).write_text(''.join(self.out) + '</svg>\n', encoding='utf-8')


def heating():
    rows = load('curves.csv')
    g = Plot((0, 8), (50, 76), '任务开始后的时间（秒）', 'Tctl（℃）')
    g.grid(range(0, 9), range(50, 76, 5))
    for m in COLOR:
        v = [r for r in rows if r['mode'] == m]
        g.dots([(float(r['sec']), float(r['obs'])) for r in v], COLOR[m], 2.6, 0)
        g.line([(float(r['sec']), float(r['model'])) for r in v], INK, 1.8)
    g.legend([(NAME[m] + '实测', COLOR[m], 'dot') for m in COLOR] + [('模型', INK, 'line')])
    g.save('heating.svg')


def switching():
    rows = [r for r in load('curves.csv') if r['mode'] == 'M2']
    g = Plot((0, 8), (50, 76), '任务开始后的时间（秒）', 'Tctl（℃）')
    g.grid(range(0, 9), range(50, 76, 5))
    g.dots([(float(r['sec']), float(r['obs'])) for r in rows], COLOR['AA'], 2.6, 0)
    g.line([(float(r['sec']), float(r['one_tau'])) for r in rows], COLOR['AB'])
    g.line([(float(r['sec']), float(r['model'])) for r in rows], INK)
    g.legend([('实测（每 2 秒换边）', COLOR['AA'], 'dot'), ('区分升温和降温', INK, 'line'),
              ('不区分', COLOR['AB'], 'line')])
    g.save('switching.svg')


def intermittent():
    rows = [r for r in load('intermittent_curves.csv') if r['held'] == '3']
    g = Plot((0, 100), (48, 80), '第三轮开始后的时间（秒）', 'Tctl（℃）', w=900)
    g.grid(range(0, 101, 10), range(50, 81, 5))
    on = None
    for r in rows + [dict(busy='0', sec=rows[-1]['sec'])]:
        if r['busy'] == '1' and on is None:
            on = float(r['sec'])
        if r['busy'] == '0' and on is not None:
            a, b = g.X(on), g.X(float(r['sec']))
            g.out.append(f'<rect x="{a:.1f}" y="{g.top}" width="{b - a:.1f}" height="{g.h - g.top - g.bottom}" '
                         f'fill="#191919" fill-opacity=".06"/>')
            on = None
    g.dots([(float(r['sec']), float(r['obs'])) for r in rows], COLOR['AA'], 3.2, 0)
    g.line([(float(r['sec']), float(r['model'])) for r in rows], INK, 1.8)
    g.legend([('实测', COLOR['AA'], 'dot'), ('模型（只用第一个实测点起算）', INK, 'line')])
    g.text(g.w - g.right, 25, '灰色区域为运行 8 秒，其余为休息 6 秒', 'end', SOFT, 13)
    g.save('intermittent.svg')


def convergence():
    rows = load('convergence.csv')
    g = Plot((0.05, 2.4), (1e-7, 100), '步长 h（秒）', '最大误差（℃）', logx=True, logy=True)
    sup = str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹')
    g.grid([.0625, .125, .25, .5, 1, 2], [10. ** k for k in range(-7, 3)],
           lambda v: f'{v:g}', lambda v: '10' + str(round(log10(v))).translate(sup))
    style = [('Euler', '显式 Euler（1 阶）', '#257de0'), ('BE', '隐式 Euler（1 阶）', '#f47230'),
             ('Heun', '改进 Euler（2 阶）', '#00b894'), ('RK4', 'RK4（4 阶）', '#191919')]
    for key, _, c in style:
        pts = [(float(r['h']), float(r['error'])) for r in rows if r['method'] == key]
        g.line(pts, c)
        g.dots(pts, c)
    g.legend([(n, c, 'line') for _, n, c in style])
    g.save('convergence.svg')


def crossing():
    rows = [r for r in load('crossing.csv') if r['model'] and r['observed']]
    g = Plot((0, 8), (0, 8), '实测到达时间（秒）', '模型预测时间（秒）', w=560, h=500)
    g.grid(range(0, 9), range(0, 9))
    g.line([(0, 0), (8, 8)], SOFT, 1.5, '6 4')
    for m in COLOR:
        g.dots([(float(r['observed']), float(r['model'])) for r in rows if r['mode'] == m], COLOR[m])
    g.legend([(m, COLOR[m], 'dot') for m in COLOR])
    g.text(g.w - g.right, 25, '虚线表示预测与实测相同', 'end', SOFT, 13)
    g.save('crossing.svg')


def cycles():
    info = json.loads(Path('parameters.json').read_text(encoding='utf-8'))['intermittent']
    p = Params(info['tau_up'], info['tau_down'], info['E'])
    g = Plot((0, 6), (56, 76), '每次休息的时间（秒）', '稳定后的最高 Tctl（℃）')
    g.grid(range(0, 7), range(56, 77, 4))
    g.limit(70, '上限 70℃')
    for m in COLOR:
        pts = [(k / 20, cycle_peak_exact(m, 2, k / 20, p)) for k in range(1, 121)]
        g.line(pts, COLOR[m])
        g.dots([(float(r['off']), float(r['peak'])) for r in load('cycles.csv')
                if r['mode'] == m and r['on'] == '2'], COLOR[m])
    g.legend([(NAME[m], COLOR[m], 'line') for m in COLOR])
    g.text(g.w - g.right, 25, '每次运行 2 秒', 'end', SOFT, 13)
    g.save('cycles.svg')


if __name__ == '__main__':
    for draw in (heating, switching, intermittent, convergence, crossing, cycles):
        draw()
