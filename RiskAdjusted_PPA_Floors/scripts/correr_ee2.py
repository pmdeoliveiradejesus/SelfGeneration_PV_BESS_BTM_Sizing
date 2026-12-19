#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Second batch for the Energy Economics paper (battery 185 US$/kWh, 17 years, excess term L1, degradation).
Resumable: a step is skipped if its results_summary exists; evaluar_diseno.py resumes on its own.
  A. Divergence sweep: battery 150 US$/kWh, capacity tariffs x0.5 / x1.5, spot level x0.75 / x1.25,
     daily spread x0.5 / x1.5.
  B. Risk-aware designs: CVaR of the NPV over the 17 years as scenarios (beta 0.8 with weight 0.5 and 1;
     beta 0.9 with weight 1) and minimax regret against the 17 single-year optima.
  C. Year-by-age evaluation (bootstrap input) of the four risk-aware designs.
Usage: python correr_ee2.py
"""
import os, sys, subprocess, time

PY = sys.executable
COM = ['--excesos=l1', '--deg=lin', '--sin-horario']
R = lambda tag: f'results_summary_17years_excl1_deg_{tag}gurobi.csv'
A = [('battery 150', ['--cbess=150', '--tag=cbess150'], R('cbess150_')),
     ('capacity tariffs x0.5', ['--kpot=0.5'], R('kp0.5_')), ('capacity tariffs x1.5', ['--kpot=1.5'], R('kp1.5_')),
     ('spot level x0.75', ['--precio-nivel=0.75'], R('pl0.75_')), ('spot level x1.25', ['--precio-nivel=1.25'], R('pl1.25_')),
     ('daily spread x0.5', ['--precio-dif=0.5'], R('pd0.5_')), ('daily spread x1.5', ['--precio-dif=1.5'], R('pd1.5_'))]
Bk = [('CVaR 0.8, weight 0.5', ['--riesgo=cvar:0.8:0.5'], R('cvar0.8-0.5_')),
      ('CVaR 0.8, weight 1', ['--riesgo=cvar:0.8:1'], R('cvar0.8-1_')),
      ('CVaR 0.9, weight 1', ['--riesgo=cvar:0.9:1'], R('cvar0.9-1_')),
      ('minimax regret', ['--riesgo=regret'], R('regret_'))]
steps = [(n, [PY, 'pvbess_multianual.py', '17years'] + COM + a, out) for n, a, out in A + Bk]
steps += [(f'evaluate {out}', [PY, 'evaluar_diseno.py', out, '--pasos=3'], None) for _, _, out in Bk]

t0 = time.time()
for name, args, out in steps:
    if out and os.path.exists(out):
        print(f'== {name}: done'); continue
    if args[1] == 'evaluar_diseno.py' and not os.path.exists(args[2]):
        print(f'== {name}: design missing, skipped'); continue
    print(f'== {name} ({(time.time() - t0) / 60:.0f} min elapsed)', flush=True)
    r = subprocess.run(args)
    if r.returncode:
        print(f'!! {name} failed (exit {r.returncode}); continuing', flush=True)
print(f'All done in {(time.time() - t0) / 60:.0f} min')
