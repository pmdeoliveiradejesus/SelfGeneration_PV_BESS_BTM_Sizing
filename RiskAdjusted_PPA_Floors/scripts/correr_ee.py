#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Runs for the Energy Economics paper (risk and contracts), battery 185 US$/kWh (J. Energy Storage costs).
Resumable: each step is skipped if its output exists; evaluar_diseno.py resumes on its own.
  1. TYNDP 2028-2047 at 185 US$/kWh: optimal design, and the 17-year central design fixed (tag ee185,
     so the Applied Energy files at 125 US$/kWh are not overwritten).
  2. Year-by-age evaluation (evaluar_diseno.py --pasos=3) of four designs: 17-year central, synthetic
     year, y2020 (no battery) and y2022 (largest battery).
Usage: python correr_ee.py
"""
import os, sys, subprocess, time

PY = sys.executable
COM = ['--excesos=l1', '--deg=lin', '--sin-horario']
CEN = 'results_summary_17years_excl1_deg_gurobi.csv'
steps = [
    ('TYNDP optimum, 185', [PY, 'pvbess_multianual.py', 'futuro_tyndp', '--cronologico'] + COM + ['--tag=ee185'],
     'results_summary_futuro_tyndp_excl1_deg_crono_ee185_gurobi.csv'),
    ('TYNDP, 17-year design fixed', [PY, 'pvbess_multianual.py', 'futuro_tyndp', '--cronologico', f'--fijar={CEN}'] + COM + ['--tag=ee185'],
     'results_summary_futuro_tyndp_excl1_deg_crono_fx-17years_excl1_deg_gurobi_ee185_gurobi.csv'),
]
for d in [CEN, 'results_summary_publicado_excl1_deg_gurobi.csv',
          'results_summary_y2020_excl1_deg_gurobi.csv', 'results_summary_y2022_excl1_deg_gurobi.csv']:
    steps.append((f'evaluate {d}', [PY, 'evaluar_diseno.py', d, '--pasos=3'], None))

t0 = time.time()
for name, args, out in steps:
    if out and os.path.exists(out):
        print(f'== {name}: done ({out})'); continue
    print(f'== {name} ({(time.time() - t0) / 60:.0f} min elapsed)', flush=True)
    r = subprocess.run(args)
    if r.returncode:
        sys.exit(f'Failed: {name}')
print(f'All done in {(time.time() - t0) / 60:.0f} min')
