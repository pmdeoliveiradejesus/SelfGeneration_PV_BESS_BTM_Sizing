#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Year-by-age evaluation of a fixed design over the historical years (input for the bootstrap and the
contract-risk analysis of the Energy Economics paper).

The design and the contracted capacities of <results_summary_*.csv> are fixed, and the dispatch is
re-optimized for each historical year y = 2007..2023 (single-year sets y2007 ... y2023) and for each
project age k with the capacities of that age:
  PV: c_k = 1 - d_pv (k-1)      BESS: c_k = 1 - d_b * age_k (age restarts at mid-life if replaced)
Ages not solved are interpolated later (--pasos=k solves every k-th age, plus the last one).

Usage:  python evaluar_diseno.py <results_summary_*.csv> [--pasos=3] [--solver=gurobi] [--anios=2007-2023] [--sin-ciclos]
        With a degradation design, the cycle-life cap N_cyc/20 per year is enforced and the output is eval_<tag>_cy.csv.
Output: eval_<tag>.csv, one row per (year, age) with the annual flows in constant 2024 US$:
        CF, Eb, Es, CP, excess charges, Eb0, CP0, O&M, Xb (spot value of purchases), X0 (spot value
        of the load), Wb, Ws. The run is resumable: rows already in eval_<tag>.csv are skipped.
"""
import sys, os, csv, subprocess, time

SUMM = sys.argv[1]
arg = lambda name, dflt: next((a.split('=', 1)[1] for a in sys.argv if a.startswith(f'--{name}=')), dflt)
SOLVER, PASOS = arg('solver', 'gurobi'), int(arg('pasos', 3))
y0, y1 = map(int, arg('anios', '2007-2023').split('-'))
d = {r['Variable']: r['Value'] for r in csv.DictReader(open(SUMM, encoding='utf-8'))}
EXCF = {'exact': ['--excesos'], 'True': ['--excesos'], 'l1': ['--excesos=l1']}.get(d.get('Excess-power term', ''), [])
# cycle-life cap of the design (N_cyc over the 20-year life), enforced year by year in the evaluation
CYC = float(d['N_cyc']) / 20 if d.get('Degradation') == 'lin' and '--sin-ciclos' not in sys.argv else None
if CYC:
    EXCF = EXCF + [f'--ciclos-anuales={CYC:g}']
import re as _re
_m = _re.search(r'_tx([0-9.]+)-([0-9.]+)', d['Tag'])     # export tax and generation toll of the design
if _m:
    EXCF = EXCF + [f'--tasa-export={_m.group(1)}', f'--peaje-gen={_m.group(2)}']
tag0 = d['Tag']
f = lambda k: float(d[k])
d_pv, d_b = f('d_pv'), f('d_b')
z = round(f('Battery replaced (z)'))
n = 20; R = n // 2
ks = sorted(set(list(range(1, n + 1, PASOS)) + [n] + ([R, R + 1] if z else [])))
years = list(range(y0, y1 + 1))


def caps(k):
    age = (k - 1) % R if z else k - 1
    return 1 - d_pv * (k - 1), 1 - d_b * age


OUT = f'eval_{tag0}' + ('_cy' if CYC else '') + '.csv'
COLS = ['year', 'k', 'c_pv', 'c_bess', 'CF', 'Eb', 'Es', 'CP', 'EXC', 'Eb0', 'CP0', 'OaM', 'Xb', 'X0', 'Wb', 'Ws', 'status']
KEYS = {'CF': 'Cash flow CF', 'Eb': 'Energy purchases Eb', 'Es': 'Energy sales Es', 'CP': 'Capacity charges CP',
        'EXC': 'Excess-power charges', 'Eb0': 'Purchases without project Eb0', 'CP0': 'Capacity charges without project CP0',
        'OaM': 'O&M of assets', 'Xb': 'Spot value of purchases Xb', 'X0': 'Spot value of load X0',
        'Wb': 'Energy bought Wb', 'Ws': 'Energy sold Ws', 'status': 'Status'}
done = set()
if os.path.exists(OUT):
    done = {(int(r['year']), int(r['k'])) for r in csv.DictReader(open(OUT, encoding='utf-8'))}
else:
    with open(OUT, 'w', newline='', encoding='utf-8') as fo:
        csv.writer(fo).writerow(COLS)

todo = [(k, y) for k in ks for y in years if (y, k) not in done]
print(f'{tag0}: {len(ks)} ages x {len(years)} years = {len(ks) * len(years)} runs, {len(todo)} pending', flush=True)
t0 = time.time()
for j, (k, y) in enumerate(todo, 1):
    cpv, cbs = caps(k)
    args = [sys.executable, 'pvbess_multianual.py', f'y{y}', f'--solver={SOLVER}', f'--fijar={SUMM}',
            f'--cap-pv={cpv:.6f}', f'--cap-bess={cbs:.6f}', '--sin-horario', f'--tag=ev{k}'] + EXCF
    r = subprocess.run(args, capture_output=True, text=True)
    out = [l for l in r.stdout.splitlines() if 'Written results_summary_' in l]
    if r.returncode or not out:
        sys.exit(f'Failed: {" ".join(args)}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}')
    fn = out[-1].split('Written ')[1].strip()
    dd = {row['Variable']: row['Value'] for row in csv.DictReader(open(fn, encoding='utf-8'))}
    row = [y, k, cpv, cbs] + [dd.get(KEYS[c], '') for c in COLS[4:]]
    with open(OUT, 'a', newline='', encoding='utf-8') as fo:
        csv.writer(fo).writerow(row)
    for p in (fn, fn.replace('results_summary_', 'results_by_year_'), f'{SOLVER}_' + fn[len('results_summary_'):-4] + '.log'):
        try:
            os.remove(p)
        except OSError:
            pass
    el = time.time() - t0
    print(f'  [{j}/{len(todo)}] y{y} k={k:2d}  CF {float(dd[KEYS["CF"]]):>12,.0f}  {dd["Status"]}  '
          f'({el / 60:.1f} min, ~{el / j * (len(todo) - j) / 60:.0f} min left)', flush=True)
print(f'Written {OUT}')
