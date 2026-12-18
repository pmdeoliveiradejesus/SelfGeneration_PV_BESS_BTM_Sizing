#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ex-post validation of the discounted-equivalent degradation factors, and IRR / payback with degradation.

For a design solved with --deg=lin (its results_summary CSV), the design and contracted capacities are
fixed and the dispatch is re-optimized for every project year k = 1..n with the capacities of that year,
  PV:   c_k = 1 - d_pv (k-1)            BESS: c_k = 1 - d_b * age_k (age restarts at mid-life if replaced)
over each historical year of the set (Y = 1 runs y2007 ... y2023). The cash flow of project year k is the
average over the historical years. Then
  NPV_exact = sum_k CF_k (1+e)^(k-1) / (1+i)^k - CAPEX - net replacement cost,
which is compared with the NPV of the average-year model, and the IRR and discounted payback are computed
from the year-by-year flows (replacement outflow at year R and salvage value at year n).

Usage:  python validar_degradacion.py <results_summary_*.csv> [--solver=gurobi] [--pasos=1]
        --pasos=k   solve every k-th project year and interpolate (k = 1: all 20 years)
Output: validacion_degradacion_<tag>.csv and .md
"""
import sys, os, csv, subprocess
import numpy as np
import numpy_financial as npf

SUMM = sys.argv[1]
SOLVER = next((a.split('=')[1] for a in sys.argv if a.startswith('--solver=')), 'gurobi')
PASOS = int(next((a.split('=')[1] for a in sys.argv if a.startswith('--pasos=')), 1))
d = {r['Variable']: r['Value'] for r in csv.DictReader(open(SUMM, encoding='utf-8'))}
EXCF = {'exact': ['--excesos'], 'True': ['--excesos'], 'l1': ['--excesos=l1']}.get(d.get('Excess-power term', ''), [])   # same tariff model as the design
if '--l1' in sys.argv:            # linear bound for the dispatch (charges still evaluated with the exact norm)
    EXCF = ['--excesos=l1']
tag0 = d['Tag']
f = lambda k: float(d[k])
d_pv, d_b, eol, rho = f('d_pv'), f('d_b'), f('EOL'), f('rho')
i, n, e = f('Discount rate i'), 20, 0.025
Sc, cb = 1.2, f('CAPEX_BESS unit')
C, z = f('BESS capacity C'), round(f('Battery replaced (z)'))
R = n // 2
years = ['publicado'] if d['Conjunto'] == 'publicado' else \
        list(range(2007, 2024)) if d['Conjunto'] in ('17years', '17years_aj') else \
        [y for y in range(2007, 2024) if y not in (2021, 2022)] if d['Conjunto'] == '15years' else None
assert years, 'validation implemented for 17years / 15years designs'
ks = sorted(set(list(range(1, n + 1, PASOS)) + [n] + ([R, R + 1] if z else [])))


def caps(k):
    age = (k - 1) % R if z else k - 1
    return 1 - d_pv * (k - 1), 1 - d_b * age


PEND = []


def borrar():
    """Remove temporary run files; Dropbox may hold a lock for a moment, so retry later."""
    for p in PEND[:]:
        try:
            os.remove(p); PEND.remove(p)
        except FileNotFoundError:
            PEND.remove(p)
        except PermissionError:
            pass


CFy = {}
for k in ks:
    cpv, cbs = caps(k)
    vals = []
    for y in years:
        args = [sys.executable, 'pvbess_multianual.py', y if isinstance(y, str) else f'y{y}', f'--solver={SOLVER}', f'--fijar={SUMM}',
                f'--cap-pv={cpv:.6f}', f'--cap-bess={cbs:.6f}', '--sin-horario', f'--tag=vd{k}'] + EXCF
        r = subprocess.run(args, capture_output=True, text=True)
        out = [l for l in r.stdout.splitlines() if 'Written results_summary_' in l]
        if r.returncode or not out:
            sys.exit(f'Failed: {" ".join(args)}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}')
        fn = out[-1].split('Written ')[1].strip()
        dd = {row['Variable']: row['Value'] for row in csv.DictReader(open(fn, encoding='utf-8'))}
        vals.append(float(dd['Cash flow CF']))
        PEND += [fn, fn.replace('results_summary_', 'results_by_year_')]
        borrar()
    CFy[k] = np.mean(vals)
    print(f'project year {k:2d}: c_pv {cpv:.3f}, c_bess {cbs:.3f}, mean cash flow {CFy[k]:,.0f} US$', flush=True)

kk = np.array(ks); cfk = np.array([CFy[k] for k in ks])
CF = np.interp(np.arange(1, n + 1), kk, cfk)                      # all project years
esc = (1 + e) ** np.arange(n)
flows_op = CF * esc
CAPEX = f('CAPEX I0')
unit = rho * Sc * cb * C
salv = max(0.0, 1 - (n - R) / ((1 - eol) / d_b)) if z else 0.0
flows = np.concatenate([[-CAPEX], flows_op])
if z:
    flows[R] -= unit * (1 + e) ** R                                 # replacement at the start of year R + 1
    flows[n] += salv * unit * (1 + e) ** n                          # salvage value of the second battery
disc = flows / (1 + i) ** np.arange(n + 1)
NPV_exact = disc.sum()
IRR = npf.irr(flows) * 100
cum = np.cumsum(disc)
pb = next((t - 1 + (-cum[t - 1]) / disc[t] for t in range(1, n + 1) if cum[t] >= 0 and disc[t] > 0), float('nan'))
NPV_model = f('NPV')
tagv = tag0
with open(f'validacion_degradacion_{tagv}.csv', 'w', newline='') as fo:
    w = csv.writer(fo); w.writerow(['k', 'c_pv', 'c_bess', 'CF_k (constant 2024 US$)', 'flow escalated', 'discounted'])
    for k in range(1, n + 1):
        cpv, cbs = caps(k)
        w.writerow([k, cpv, cbs, CF[k - 1], flows[k], disc[k]])
L = [f'# Ex-post validation of the degradation model: {tagv}', '',
     f'Design: C = {C:,.0f} kWh, replacement z = {z}; d_pv = {d_pv}, d_b = {d_b}, years {years[0]}-{years[-1]}, '
     f'{len(ks)} project years solved ({len(ks) * len(years)} dispatch runs).', '',
     f'- NPV of the average-year model (equivalent factors): {NPV_model:,.0f} US$',
     f'- NPV year by year (exact capacities):              {NPV_exact:,.0f} US$',
     f'- Difference: {NPV_exact - NPV_model:,.0f} US$ ({100 * (NPV_exact / NPV_model - 1):+.2f} %)',
     f'- IRR (year-by-year flows): {IRR:.2f} %',
     f'- Discounted payback: {pb:.2f} years']
open(f'validacion_degradacion_{tagv}.md', 'w').write('\n'.join(L) + '\n')
print('\n'.join(L))

import time
for _ in range(10):
    borrar()
    if not PEND:
        break
    time.sleep(3)
if PEND:
    print('Temporary files still locked (delete them later):', *PEND, sep='\n  ')
