#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fifth revision batch for the Energy Economics paper (run after correr_ee7.py). Resumable.
Second stress test: the regression forecast SRM-27/47 of Applied Energy (input set futuro_tmy, TMY weather),
battery 185 USD/kWh (--tag=ee185): every design fixed, plus the optimum.
Usage: python correr_ee8.py   (12 cases)
"""
import os, sys, subprocess, time

PY = sys.executable
COM = ['--excesos=l1', '--deg=lin', '--sin-horario']
S = lambda t: f'results_summary_{t}.csv'
DESIGNS = ['17years_excl1_deg_gurobi', '17years_excl1_deg_cvar0.8-0.5_gurobi', '17years_excl1_deg_cvar0.8-0.99_gurobi',
           '17years_excl1_deg_cvar0.9-0.99_gurobi', '17years_excl1_deg_cvar0.8-0.5dev_gurobi',
           '17years_excl1_deg_cvar0.8-0.99dev_gurobi', '17years_excl1_deg_regret_gurobi', 'publicado_excl1_deg_gurobi',
           'y2007_2015_excl1_deg_gurobi', 'y2020_excl1_deg_gurobi', 'y2022_excl1_deg_gurobi']
st = 'futuro_tmy'
steps = [(f'{st}, optimum (185)', [PY, 'pvbess_multianual.py', st, '--cronologico'] + COM + ['--tag=ee185'],
          f'results_summary_{st}_excl1_deg_crono_ee185_gurobi.csv')]
for tag in DESIGNS:
    steps.append((f'{st}, {tag} fixed', [PY, 'pvbess_multianual.py', st, '--cronologico', f'--fijar={S(tag)}'] + COM + ['--tag=ee185'],
                  f'results_summary_{st}_excl1_deg_crono_fx-{tag}_ee185_gurobi.csv'))
t0 = time.time()
for name, args, out in steps:
    if os.path.exists(out):
        print(f'== {name}: done'); continue
    fx = [a for a in args if a.startswith('--fijar=')]
    if fx and not os.path.exists(fx[0].split('=', 1)[1]):
        print(f'== {name}: design file missing, skipped'); continue
    print(f'== {name} ({(time.time() - t0) / 60:.0f} min elapsed)', flush=True)
    if subprocess.run(args).returncode:
        print(f'!! {name} failed; continuing', flush=True)
    elif not os.path.exists(out):
        print(f'!! {name}: expected {out} was not written', flush=True)
print(f'All done in {(time.time() - t0) / 60:.0f} min')
