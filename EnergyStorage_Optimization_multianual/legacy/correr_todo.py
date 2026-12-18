#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Runs every case of the short Energy Storage paper with Gurobi (ThinkPad) and collects one table.

Cases (all MILP, cyclic SOC unless stated):
  P0  synthetic 2024, published model (no cyclic SOC, no degradation)   -> must give NPV 3,623,548.51
  P1  synthetic 2024, no degradation
  P2  synthetic 2024, degradation 'base'
  P3  synthetic 2024, no degradation, without optimized contracting (P1-P5 = 1000 kW)
  P4  synthetic 2024, degradation 'base', without optimized contracting
  M1  17 years 2007-2023, no degradation
  M2  17 years, degradation 'base'
  M3  17 years, no degradation, without optimized contracting
  M4  17 years, degradation 'base', without optimized contracting
  M5  17 years, degradation with mid-life replacement (cost factor 1.0)
  M6  17 years, degradation with mid-life replacement (cost factor 0.5)

Usage (from the folder EnergyStorage_Optimization_multianual):
    python correr_todo.py                    # all cases (about 45-60 min on the ThinkPad)
    python correr_todo.py --saltar           # skip cases whose summary CSV already exists
    python correr_todo.py P1 M2              # only the listed cases
Output: logs/<case>.txt (full solver output), gurobi_*.log, the usual results_*.csv and
        tabla_casos_articulo.csv (one column per case, with the solve time).
"""
import sys, os, csv, time, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
SCRIPT = 'PV_BESS_sizing_model_Gurobi_MILP_multianual.py'

CASES = {
    'P0': (['publicado', 'MILP', 'noCiclico'], 'publicado_MILP_Gurobi'),
    'P1': (['publicado', 'MILP', 'ciclico'], 'publicado_MILP_Gurobi_ciclico'),
    'P2': (['publicado', 'MILP', 'ciclico', '--deg=base'], 'publicado_MILP_Gurobi_ciclico_deg-base'),
    'P3': (['publicado', 'MILP', 'ciclico', '--sin-contratacion'], 'publicado_MILP_Gurobi_ciclico_sincontr'),
    'P4': (['publicado', 'MILP', 'ciclico', '--deg=base', '--sin-contratacion'], 'publicado_MILP_Gurobi_ciclico_deg-base_sincontr'),
    'M1': (['17years', 'MILP', 'ciclico'], '17years_MILP_Gurobi_ciclico'),
    'M2': (['17years', 'MILP', 'ciclico', '--deg=base'], '17years_MILP_Gurobi_ciclico_deg-base'),
    'M3': (['17years', 'MILP', 'ciclico', '--sin-contratacion'], '17years_MILP_Gurobi_ciclico_sincontr'),
    'M4': (['17years', 'MILP', 'ciclico', '--deg=base', '--sin-contratacion'], '17years_MILP_Gurobi_ciclico_deg-base_sincontr'),
    'M5': (['17years', 'MILP', 'ciclico', '--deg=repl', '--repl-cost=1.0'], '17years_MILP_Gurobi_ciclico_deg-repl1'),
    'M6': (['17years', 'MILP', 'ciclico', '--deg=repl', '--repl-cost=0.5'], '17years_MILP_Gurobi_ciclico_deg-repl0.5'),
}
ROWS = ['Status', 'Solve time', 'Columns', 'Rows', 'Binaries', 'MIP gap',
        'PV capacity', 'PV inverter', 'BESS capacity C', 'BESS inverter'] + \
       [f'Contracted capacity P{p}' for p in range(1, 7)] + \
       ['Energy bought Wb', 'Energy sold Ws', 'Energy bought in P1-P5', 'BESS charged Wc', 'BESS discharged Wd',
        'PV generated wpvmx', 'PV used wpv', 'PV clipping', 'Equivalent cycles per year', 'f_pv', 'f_bess',
        'CAPEX I0', 'Battery replacement (PV)', 'O&M of assets', 'Energy sales Es', 'Energy purchases Eb',
        'Capacity charges CP', 'Cash flow CF', 'NPV', 'IRR escalated CF',
        'Asset LCOE (Wl)', 'Grid payments G', 'Export revenue S', 'Supply LCOE LCOE_s (Wl)',
        'Grid-only LCOE 0 (Wl)', 'V = LCOE0 - LCOE_s']

args = [a for a in sys.argv[1:] if not a.startswith('--')]
saltar = '--saltar' in sys.argv
todo = args or list(CASES)
os.makedirs('logs', exist_ok=True)

for c in todo:
    cli, tag = CASES[c]
    summ = f'results_summary_multianual_{tag}.csv'
    if saltar and os.path.exists(summ):
        print(f'{c}: ya existe {summ}, se salta', flush=True)
        continue
    print(f'{c}: python {SCRIPT} {" ".join(cli)}', flush=True)
    t0 = time.time()
    with open(os.path.join('logs', f'{c}.txt'), 'w', encoding='utf-8') as lg:
        r = subprocess.run([sys.executable, SCRIPT] + cli, stdout=lg, stderr=subprocess.STDOUT,
                           env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    print(f'    terminado en {time.time() - t0:,.0f} s (codigo {r.returncode})', flush=True)
    if r.returncode != 0:
        print(f'    ERROR: revise logs/{c}.txt', flush=True)

# Consolidated table
tabla = {}
for c, (cli, tag) in CASES.items():
    summ = f'results_summary_multianual_{tag}.csv'
    if os.path.exists(summ):
        tabla[c] = {r['Variable']: r['Value'] for r in csv.DictReader(open(summ, encoding='utf-8'))}
with open('tabla_casos_articulo.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['Variable'] + list(tabla))
    w.writerow(['Args'] + [' '.join(CASES[c][0]) for c in tabla])
    for k in ROWS:
        w.writerow([k] + [tabla[c].get(k, '') for c in tabla])
print(f'\nEscrito tabla_casos_articulo.csv con {len(tabla)} casos: {", ".join(tabla)}')
if 'P0' in tabla:
    npv0 = float(tabla['P0']['NPV'])
    print(f'Control P0 (modelo publicado): NPV {npv0:,.2f} USD (esperado 3,623,548.51)')
