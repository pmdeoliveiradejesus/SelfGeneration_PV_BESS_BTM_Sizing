#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Revision runs for the Energy Economics paper (second simulated review round), battery 185 USD/kWh.
Resumable: steps with existing outputs are skipped; evaluar_diseno.py resumes on its own.
  A. Input sets for rolling out-of-sample designs: 2007-2011, 2007-2013, 2007-2017, 2007-2019.
  B. Designs: CVaR with lambda = 0.99 (beta 0.8 and 0.9; avoids the lambda = 1 degeneracy), the 17-year
     design with the 7 % tax on the value of electricity production on exports (no generation toll),
     and the four rolling out-of-sample designs.
  C. TYNDP 2028-2047 with fixed designs not yet evaluated (synthetic year, optimum of 2020, CVaR 0.99).
  D. Year-by-age evaluation WITH the cycle-life cap (eval_*_cy.csv) of every design in the paper.
Usage: python correr_ee4.py
"""
import os, sys, subprocess, time

PY = sys.executable
COM = ['--excesos=l1', '--deg=lin', '--sin-horario']
S = lambda t: f'results_summary_{t}_gurobi.csv'
ROLL = [(2007, 2011), (2007, 2013), (2007, 2017), (2007, 2019)]
steps = []
for a, b in ROLL:
    steps.append((f'build y{a}_{b}', [PY, 'construir_factorial.py', f'rango:{a}-{b}'], f'periodo_y{a}_{b}.inc'))
designs = [('CVaR 0.8, lambda 0.99', ['17years', '--riesgo=cvar:0.8:0.99'], '17years_excl1_deg_cvar0.8-0.99'),
           ('CVaR 0.9, lambda 0.99', ['17years', '--riesgo=cvar:0.9:0.99'], '17years_excl1_deg_cvar0.9-0.99'),
           ('17 years, export tax 7 %', ['17years', '--tasa-export=0.07'], '17years_excl1_deg_tx0.07-0')]
designs += [(f'design {a}-{b}', [f'y{a}_{b}'], f'y{a}_{b}_excl1_deg') for a, b in ROLL]
for name, args, tag in designs:
    steps.append((name, [PY, 'pvbess_multianual.py'] + args + COM, S(tag)))
for tag in ['publicado_excl1_deg', 'y2020_excl1_deg', '17years_excl1_deg_cvar0.8-0.99', '17years_excl1_deg_cvar0.9-0.99']:
    steps.append((f'TYNDP, {tag} fixed', [PY, 'pvbess_multianual.py', 'futuro_tyndp', '--cronologico', f'--fijar={S(tag)}'] + COM + ['--tag=ee185'],
                  f'results_summary_futuro_tyndp_excl1_deg_crono_fx-{tag}_gurobi_ee185_gurobi.csv'))
EV = ['17years_excl1_deg', '17years_excl1_deg_cvar0.8-0.5', '17years_excl1_deg_cvar0.8-0.99', '17years_excl1_deg_cvar0.9-0.99',
      'y2007_2015_excl1_deg', 'y2016_2023_excl1_deg', 'publicado_excl1_deg', '17years_excl1_deg_regret', 'y2020_excl1_deg', 'y2022_excl1_deg',
      '17years_excl1_deg_tx0.07-0'] + [f'y{a}_{b}_excl1_deg' for a, b in ROLL]
for tag in EV:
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
