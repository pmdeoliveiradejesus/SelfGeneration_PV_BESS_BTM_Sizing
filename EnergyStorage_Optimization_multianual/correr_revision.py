#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Runs every case of the revised paper with Gurobi, in order of priority, and collects one table.
Cases already solved (results_summary_<tag>.csv present) are skipped, so the script can be stopped
and restarted. Before running, build the factorial sets once:  python construir_factorial.py all

Usage:
    python correr_revision.py              # all cases (several hours on the ThinkPad)
    python correr_revision.py A4 S1 S2     # only these cases
    python correr_revision.py --lista      # list the cases
Output: logs/<case>.txt, results_*.csv, tabla_revision.csv (one column per case, with solve times)
"""
import sys, os, csv, time, subprocess

HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
G = ['--solver=gurobi']
C = {
    # reference: hard contracted-power cap, as in the 2026 paper
    'R0': ['publicado', '--nociclico'],                       # published model: NPV 3,623,548.51
    'R1': ['publicado'],                                      # same, cyclic SOC
    'R2': ['17years', '--sin-horario'],
    'R3': ['publicado', '--deg=lin'],
    'R4': ['17years', '--deg=lin', '--sin-horario'],
    # main results: 6.1TD excess-power term, cyclic SOC
    'A1': ['publicado', '--excesos'],
    'A2': ['publicado', '--excesos', '--deg=lin'],
    'A3': ['17years', '--excesos=l1'],
    'A4': ['17years', '--excesos=l1', '--deg=lin'],              # central case
    # value of optimal contracting (P1-P5 = 1000 kW)
    'B1': ['publicado', '--sin-contratacion'],
    'B2': ['publicado', '--sin-contratacion', '--deg=lin'],
    'B3': ['17years', '--sin-contratacion', '--sin-horario'],
    'B4': ['17years', '--sin-contratacion', '--deg=lin', '--sin-horario'],
    # factorial decomposition (excess term, no degradation)
    'F1': ['sint17', '--excesos=l1', '--sin-horario'],          # averaged PV + 17-year prices
    'F2': ['pv17_p2024', '--excesos=l1', '--sin-horario'],      # 17 PV years + 2024 prices
    'F3': ['15years', '--excesos=l1', '--sin-horario'],         # without 2021-2022
    # replacement decision on the central case
    'D1': ['17years', '--excesos=l1', '--deg=lin', '--repl=yes', '--sin-horario'],
    'D2': ['17years', '--excesos=l1', '--deg=lin', '--repl=no', '--sin-horario'],
    'D3': ['17years', '--excesos=l1', '--deg=lin', '--rho=0.5', '--tag=rho0.5', '--sin-horario'],
    # sensitivity on the central case
    'S1': ['17years', '--excesos=l1', '--deg=lin', '--db=0.01', '--tag=db0.01', '--sin-horario'],
    'S2': ['17years', '--excesos=l1', '--deg=lin', '--db=0.02', '--tag=db0.02', '--sin-horario'],
    # S3: with 4000 cycles, replacing or not is nearly a tie and Gurobi branches for hours on z;
    # solve both branches separately (root-integral, minutes each) and keep the better one
    'S3n': ['17years', '--excesos=l1', '--deg=lin', '--ncyc=4000', '--repl=no', '--tag=ncyc4000', '--sin-horario'],
    'S3y': ['17years', '--excesos=l1', '--deg=lin', '--ncyc=4000', '--repl=yes', '--tag=ncyc4000', '--sin-horario'],
    'S4': ['17years', '--excesos=l1', '--deg=lin', '--ncyc=8000', '--tag=ncyc8000', '--sin-horario'],
    'S5': ['17years', '--excesos=l1', '--deg=lin', '--cbess=120', '--tag=cbess120', '--sin-horario'],
    'S6': ['17years', '--excesos=l1', '--deg=lin', '--cbess=250', '--tag=cbess250', '--sin-horario'],
    'S7': ['17years', '--excesos=l1', '--deg=lin', '--i=0.06', '--tag=i0.06', '--sin-horario'],
    'S8': ['17years', '--excesos=l1', '--deg=lin', '--i=0.09', '--tag=i0.09', '--sin-horario'],
    # Iberian gas-cap adjustment 2022-2023 (needs 17years_aj, see construir_factorial.py)
    'AJ': ['17years_aj', '--excesos=l1', '--deg=lin', '--sin-horario'],
    # HiGHS cross-check (open source; excess term as linear upper bound)
    'H1': ['publicado', '--solver=highs'],
    'H2': ['publicado', '--excesos', '--solver=highs'],
    # linear (L1) bound of the excess term with Gurobi, synthetic year, to compare with the exact cone (A1, A2)
    'A1l': ['publicado', '--excesos=l1'],
    'A2l': ['publicado', '--excesos=l1', '--deg=lin'],
}
for y in range(2007, 2024):                                    # single real years, Y = 1
    C[f'Y{y}'] = [f'y{y}', '--excesos=l1', '--sin-horario']
# regret: synthetic-year designs (A1, A2) evaluated over 17 years (added once A1/A2 exist)
EXACT = {'X4': ('A4', ['17years', '--excesos', '--deg=lin', '--tlim=7200', '--gap=0.001', '--sin-horario'])}
REGRET = {'G1': ('A1', ['17years', '--excesos=l1', '--sin-horario'], '--fijar-equipos'),
          'G2': ('A1', ['17years', '--excesos=l1', '--sin-horario'], '--fijar'),
          'G3': ('A2', ['17years', '--excesos=l1', '--deg=lin', '--repl=no', '--sin-horario'], '--fijar-equipos'),
          'G4': ('A2', ['17years', '--excesos=l1', '--deg=lin', '--repl=no', '--sin-horario'], '--fijar')}
ORDER = ['R0', 'R1', 'A1', 'A2', 'H1', 'H2', 'A1l', 'A2l', 'A4', 'A3', 'B1', 'B2', 'B4', 'B3', 'R3', 'R4', 'R2', 'G1', 'G2', 'G3', 'G4',
         'F1', 'F2', 'F3', 'D1', 'D2', 'D3', 'S1', 'S2', 'S3n', 'S3y', 'S4', 'S5', 'S6', 'S7', 'S8', 'AJ'] + [f'Y{y}' for y in range(2007, 2024)] + ['X4']


def tag_of(case):
    """Ask the model for its output tag without solving (dry run through the same rules)."""
    out = os.path.join('logs', f'{case}.txt')
    if os.path.exists(out):
        for line in open(out, encoding='utf-8', errors='ignore'):
            if line.startswith('Written results_summary_'):
                return line.split('results_summary_')[1].strip()[:-4]
    return None


def args_of(case):
    if case in EXACT:
        src, a = EXACT[case]
        t = tag_of(src)
        return None if not t else G + a + [f'--arranque=results_summary_{t}.csv']
    if case in REGRET:
        src, a, mode = REGRET[case]
        t = tag_of(src)
        if not t:
            return None
        return G + a + [f'{mode}=results_summary_{t}.csv']
    a = C[case]
    return (a if any(x.startswith('--solver=') for x in a) else G + a)


if '--lista' in sys.argv:
    for c in ORDER:
        print(c, ' '.join(C[c]) if c in C else (f'exact cone from {EXACT[c][0]}' if c in EXACT else f'regret of {REGRET[c][0]}: {REGRET[c][2]}'))
    sys.exit()
todo = [a for a in sys.argv[1:] if not a.startswith('--')] or ORDER
os.makedirs('logs', exist_ok=True)
for c in todo:
    if tag_of(c):
        print(f'{c}: ya resuelto ({tag_of(c)}), se salta', flush=True); continue
    a = args_of(c)
    if a is None:
        print(f'{c}: falta el caso de origen, se salta', flush=True); continue
    print(f'{c}: python pvbess_multianual.py {" ".join(a)}', flush=True)
    t0 = time.time()
    with open(os.path.join('logs', f'{c}.txt'), 'w', encoding='utf-8') as lg:
        r = subprocess.run([sys.executable, 'pvbess_multianual.py'] + a, stdout=lg, stderr=subprocess.STDOUT,
                           env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    print(f'    {time.time() - t0:,.0f} s, codigo {r.returncode}' + ('' if r.returncode == 0 else f' -> revise logs/{c}.txt'), flush=True)

KEYS = ['Tag', 'Status', 'Solve time', 'Nodes', 'MIP gap', 'Columns', 'Rows', 'Binaries', 'Norm constraints',
        'PV capacity', 'PV inverter', 'BESS capacity C', 'BESS inverter', 'Battery replaced (z)'] + \
       [f'Contracted capacity P{p}' for p in range(1, 7)] + \
       ['Energy bought Wb', 'Energy sold Ws', 'Energy bought in P1-P5', 'Excess energy above contract', 'Hours with excess',
        'Max excess', 'Excess-power charges', 'BESS discharged Wd', 'Equivalent cycles per year', 'PV generated wpvmx',
        'PV clipping+curtailment', 'CAPEX I0', 'Battery replacement net PV', 'O&M of assets', 'Energy sales Es',
        'Energy purchases Eb', 'Capacity charges CP', 'Savings OPEX0-OPEX', 'Cash flow CF', 'NPV', 'IRR',
        'Discounted payback', 'Asset LCOE (Wl)', 'Grid payments G', 'Export revenue S', 'Supply LCOE LCOE_s (Wl)',
        'Grid-only LCOE 0 (Wl)', 'V = LCOE0 - LCOE_s', 'f_pv', 'f_bess (no replacement)', 'f_bess (replacement)']
tab = {}
for c in ORDER:
    t = tag_of(c)
    if t and os.path.exists(f'results_summary_{t}.csv'):
        tab[c] = {r['Variable']: r['Value'] for r in csv.DictReader(open(f'results_summary_{t}.csv', encoding='utf-8'))}
with open('tabla_revision.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['Variable'] + list(tab))
    for k in KEYS:
        w.writerow([k] + [tab[c].get(k, '') for c in tab])
print(f'\ntabla_revision.csv: {len(tab)} casos')
if 'R0' in tab:
    print(f"Control R0 (modelo publicado): NPV {float(tab['R0']['NPV']):,.2f} (esperado 3,623,548.51)")
