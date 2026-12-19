#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Out-of-sample test for the Energy Economics paper (battery 185 US$/kWh, excess term L1, degradation).
  1. Builds the sets y2007_2015 (information available in 2015) and y2016_2023 (evaluation period).
  2. Optimal design with 2007-2015 (the 2015 designer) and with 2016-2023 (hindsight optimum of the
     evaluation period).
  3. Year-by-age evaluation of both designs over the 17 years (the 17-year central design is already
     evaluated), so in-sample and out-of-sample results come from the same file.
  4. The 2015 design under TYNDP 2028-2047 (tag ee185).
Resumable: steps with existing outputs are skipped. Run after correr_ee2.py has finished.
Usage: python correr_ee3.py
"""
import os, sys, subprocess, time

PY = sys.executable
COM = ['--excesos=l1', '--deg=lin', '--sin-horario']
D15, D23 = 'results_summary_y2007_2015_excl1_deg_gurobi.csv', 'results_summary_y2016_2023_excl1_deg_gurobi.csv'
steps = [
    ('build y2007_2015', [PY, 'construir_factorial.py', 'rango:2007-2015'], 'periodo_y2007_2015.inc'),
    ('build y2016_2023', [PY, 'construir_factorial.py', 'rango:2016-2023'], 'periodo_y2016_2023.inc'),
    ('design 2007-2015', [PY, 'pvbess_multianual.py', 'y2007_2015'] + COM, D15),
    ('design 2016-2023', [PY, 'pvbess_multianual.py', 'y2016_2023'] + COM, D23),
    ('evaluate 2007-2015 design', [PY, 'evaluar_diseno.py', D15, '--pasos=3'], None),
    ('evaluate 2016-2023 design', [PY, 'evaluar_diseno.py', D23, '--pasos=3'], None),
    ('TYNDP, 2007-2015 design fixed', [PY, 'pvbess_multianual.py', 'futuro_tyndp', '--cronologico', f'--fijar={D15}'] + COM + ['--tag=ee185'],
     'results_summary_futuro_tyndp_excl1_deg_crono_fx-y2007_2015_excl1_deg_gurobi_ee185_gurobi.csv'),
]
t0 = time.time()
for name, args, out in steps:
    if out and os.path.exists(out):
        print(f'== {name}: done'); continue
    print(f'== {name} ({(time.time() - t0) / 60:.0f} min elapsed)', flush=True)
    if subprocess.run(args).returncode:
        sys.exit(f'Failed: {name}')
print(f'All done in {(time.time() - t0) / 60:.0f} min')
