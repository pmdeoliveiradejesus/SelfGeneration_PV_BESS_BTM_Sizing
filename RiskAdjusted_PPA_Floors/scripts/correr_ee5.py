#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Second revision batch for the Energy Economics paper (run after correr_ee4.py). Resumable.
  A. Two-way divergence grid: battery 120 / 250 USD/kWh x spot level x0.75 / x1.25 (17 years).
  B. Developer-side risk-averse designs: CVaR of the cost of supply only (the risk borne by the
     developer of a full-supply PPA), beta 0.8 with lambda 0.5 and 0.99.
  C. TYNDP with the developer-side designs fixed, and their year-by-age evaluation with the cycle cap.
Usage: python correr_ee5.py
"""
import os, sys, subprocess, time

PY = sys.executable
COM = ['--excesos=l1', '--deg=lin', '--sin-horario']
S = lambda t: f'results_summary_{t}_gurobi.csv'
steps = []
for cb in (120, 250):
    for pl in (0.75, 1.25):
        steps.append((f'battery {cb}, spot x{pl}', [PY, 'pvbess_multianual.py', '17years', f'--cbess={cb}', f'--precio-nivel={pl}', f'--tag=cbess{cb}'] + COM,
                      S(f'17years_excl1_deg_pl{pl:g}_cbess{cb}')))
DEV = ['17years_excl1_deg_cvar0.8-0.5dev', '17years_excl1_deg_cvar0.8-0.99dev']
for r, tag in zip(['cvar:0.8:0.5:dev', 'cvar:0.8:0.99:dev'], DEV):
    steps.append((f'developer CVaR {r}', [PY, 'pvbess_multianual.py', '17years', f'--riesgo={r}'] + COM, S(tag)))
for tag in DEV:
    steps.append((f'TYNDP, {tag} fixed', [PY, 'pvbess_multianual.py', 'futuro_tyndp', '--cronologico', f'--fijar={S(tag)}'] + COM + ['--tag=ee185'],
                  f'results_summary_futuro_tyndp_excl1_deg_crono_fx-{tag}_gurobi_ee185_gurobi.csv'))
for tag in DEV:
    steps.append((f'evaluate {tag} (cycle cap)', [PY, 'evaluar_diseno.py', S(tag), '--pasos=3'], None))
t0 = time.time()
for name, args, out in steps:
    if out and os.path.exists(out):
        print(f'== {name}: done'); continue
    if args[1] == 'evaluar_diseno.py' and not os.path.exists(args[2]):
        print(f'== {name}: design missing, skipped'); continue
    print(f'== {name} ({(time.time() - t0) / 60:.0f} min elapsed)', flush=True)
    if subprocess.run(args).returncode:
        print(f'!! {name} failed; continuing', flush=True)
print(f'All done in {(time.time() - t0) / 60:.0f} min')
