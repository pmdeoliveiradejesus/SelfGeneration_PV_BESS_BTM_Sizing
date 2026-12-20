#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Third revision batch for the Energy Economics paper (run after correr_ee5.py). Resumable.
  A. Stress test with the PV output of 2009, the climate year of the TYNDP prices (set futuro_tyndp_pv09):
     every design fixed, plus the optimum, battery 185 USD/kWh (--tag=ee185).
  B. The optimum of 2022 under the standard TYNDP set (missing row of Table 9).
  C. Recent-past hold-out: actual 2024 prices repeated over 2028-2047 with the TMY weather (set futuro_r2024):
     every design fixed, plus the optimum, battery 185 USD/kWh (--tag=ee185).
  D. Applied Energy (battery 125 USD/kWh, no tag, as in correr_ronda2.py): export tax 7 % with NO generation
     toll, reference forecast and TYNDP (replaces the runs with a 0.5 EUR/MWh toll).
The input sets futuro_tyndp_pv09, futuro_r2024 and futuro_tmy already exist in this folder.
Usage: python correr_ee6.py
"""
import os, sys, subprocess, time

PY = sys.executable
COM = ['--excesos=l1', '--deg=lin', '--sin-horario']
S = lambda t: f'results_summary_{t}.csv'
DESIGNS = ['17years_excl1_deg_gurobi', '17years_excl1_deg_cvar0.8-0.5_gurobi', '17years_excl1_deg_cvar0.8-0.99_gurobi',
           '17years_excl1_deg_cvar0.9-0.99_gurobi', '17years_excl1_deg_cvar0.8-0.5dev_gurobi',
           '17years_excl1_deg_cvar0.8-0.99dev_gurobi', '17years_excl1_deg_regret_gurobi', 'publicado_excl1_deg_gurobi',
           'y2007_2015_excl1_deg_gurobi', 'y2020_excl1_deg_gurobi', 'y2022_excl1_deg_gurobi']
steps = []
# B first (one run)
steps.append(('TYNDP, optimum of 2022 fixed',
              [PY, 'pvbess_multianual.py', 'futuro_tyndp', '--cronologico', f'--fijar={S("y2022_excl1_deg_gurobi")}'] + COM + ['--tag=ee185'],
              'results_summary_futuro_tyndp_excl1_deg_crono_fx-y2022_excl1_deg_gurobi_ee185_gurobi.csv'))
# D: Applied Energy, export tax without generation toll (battery 125)
for st in ('futuro_tmy', 'futuro_tyndp'):
    steps.append((f'AE {st}, export tax 7 %, no toll',
                  [PY, 'pvbess_multianual.py', st, '--cronologico', '--cbess=125', '--tasa-export=0.07', '--peaje-gen=0'] + COM,
                  f'results_summary_{st}_excl1_deg_crono_tx0.07-0_gurobi.csv'))
# A and C
for st in ('futuro_tyndp_pv09', 'futuro_r2024'):
    steps.append((f'{st}, optimum (185)', [PY, 'pvbess_multianual.py', st, '--cronologico'] + COM + ['--tag=ee185'],
                  f'results_summary_{st}_excl1_deg_crono_ee185_gurobi.csv'))
    for tag in DESIGNS:
        steps.append((f'{st}, {tag} fixed', [PY, 'pvbess_multianual.py', st, '--cronologico', f'--fijar={S(tag)}'] + COM + ['--tag=ee185'],
                      f'results_summary_{st}_excl1_deg_crono_fx-{tag}_ee185_gurobi.csv'))
t0 = time.time()
for name, args, out in steps:
    if out and os.path.exists(out):
        print(f'== {name}: done'); continue
    fx = [a for a in args if a.startswith('--fijar=')]
    if fx and not os.path.exists(fx[0].split('=', 1)[1]):
        print(f'== {name}: design file missing, skipped'); continue
    print(f'== {name} ({(time.time() - t0) / 60:.0f} min elapsed)', flush=True)
    if subprocess.run(args).returncode:
        print(f'!! {name} failed; continuing', flush=True)
    elif out and not os.path.exists(out):
        print(f'!! {name}: expected {out} was not written (check the name printed above)', flush=True)
print(f'All done in {(time.time() - t0) / 60:.0f} min')
