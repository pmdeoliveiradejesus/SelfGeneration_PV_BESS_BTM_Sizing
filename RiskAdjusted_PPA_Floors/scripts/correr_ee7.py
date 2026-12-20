#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fourth revision batch for the Energy Economics paper (run after correr_ee6.py). Resumable.
Battery at 125 USD/kWh, the cost of Applied Energy for a project built in 2027:
  1. Evaluate the 17-year design at 125 USD/kWh (results_summary_17years_excl1_deg_cbess125_gurobi.csv, already
     solved for Applied Energy) for every historical year and project age, with the cycle cap
     -> eval_17years_excl1_deg_cbess125_gurobi_cy.csv (input of the bootstrap).
  2. The same design fixed under TYNDP-27/47 (battery 125, --tag=ee125).
Usage: python correr_ee7.py   (about 1 h; stop and relaunch at any time)
"""
import os, sys, subprocess, time

PY = sys.executable
D125 = 'results_summary_17years_excl1_deg_cbess125_gurobi.csv'
COM = ['--excesos=l1', '--deg=lin', '--sin-horario']
steps = [
    ('evaluate the 17-year design at 125 USD/kWh (cycle cap)', [PY, 'evaluar_diseno.py', D125, '--pasos=3'], None),
    ('TYNDP-27/47, 17-year design at 125 USD/kWh fixed',
     [PY, 'pvbess_multianual.py', 'futuro_tyndp', '--cronologico', f'--fijar={D125}', '--cbess=125'] + COM + ['--tag=ee125'],
     'results_summary_futuro_tyndp_excl1_deg_crono_fx-17years_excl1_deg_cbess125_gurobi_ee125_gurobi.csv'),
]
if not os.path.exists(D125):
    sys.exit(f'{D125} not found in this folder')
t0 = time.time()
for name, args, out in steps:
    if out and os.path.exists(out):
        print(f'== {name}: done'); continue
    print(f'== {name} ({(time.time() - t0) / 60:.0f} min elapsed)', flush=True)
    if subprocess.run(args).returncode:
        print(f'!! {name} failed; continuing', flush=True)
    elif out and not os.path.exists(out):
        print(f'!! {name}: expected {out} was not written (check the name printed above)', flush=True)
print(f'All done in {(time.time() - t0) / 60:.0f} min')
