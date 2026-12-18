#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Compara el dimensionamiento con datos cronologicos de varios anos con el del ano sintetico
publicado (precios 2024 + perfil PV promedio 2005-2023).

Antes de correrlo:
  python PV_BESS_sizing_model_HiGHS_MILP_multianual.py publicado MILP   # reproduce el publicado
  python PV_BESS_sizing_model_HiGHS_MILP_multianual.py 5years MILP      # y/o 19years
Uso:
  python comparar_multianual_vs_2024.py 5years [MILP]
Escribe comparacion_<conjunto>_vs_2024.md y .csv.
"""
import sys, csv
import pandas as pd

CONJ = sys.argv[1] if len(sys.argv) > 1 else '5years'
MODO = sys.argv[2] if len(sys.argv) > 2 else 'MILP'   # 'MILP' (HiGHS) o 'MILP_Gurobi'
SUF = '' if MODO == 'MILP' else '_' + MODO.replace('MILP_', '')


def leer(tag):
    d = {}
    for r in csv.DictReader(open(f'results_summary_multianual_{tag}.csv')):
        try:
            d[r['Variable']] = float(r['Value'])
        except ValueError:
            d[r['Variable']] = r['Value']
    return d


base = leer('publicado_MILP')   # caso 2024 resuelto con HiGHS (mismo optimo con Gurobi)
nuevo = leer(f'{CONJ}_{MODO}')
filas = [
    ('Diseno', 'PV capacity', 'kWp', 0), ('Diseno', 'BESS capacity C', 'kWh', 0), ('Diseno', 'BESS inverter', 'kW', 0),
    ('Diseno', 'CAPEX I0', 'USD', 0),
] + [('Potencia contratada', f'Contracted capacity P{p}', 'kW', 0) for p in range(1, 7)] + [
    ('Energia (media anual)', 'PV generated wpvmx', 'kWh/ano', 0), ('Energia (media anual)', 'PV clipping', 'kWh/ano', 0),
    ('Energia (media anual)', 'Energy bought Wb', 'kWh/ano', 0), ('Energia (media anual)', 'Energy bought in P1-P5', 'kWh/ano', 0),
    ('Energia (media anual)', 'Max purchase in P1-P5', 'kW', 0), ('Energia (media anual)', 'Energy sold Ws', 'kWh/ano', 0),
    ('Energia (media anual)', 'BESS discharged Wd', 'kWh/ano', 0),
    ('Flujos (media anual)', 'Energy purchases Eb', 'USD/ano', 0), ('Flujos (media anual)', 'Energy sales Es', 'USD/ano', 0),
    ('Flujos (media anual)', 'Capacity charges CP', 'USD/ano', 0), ('Flujos (media anual)', 'Purchases without project Eb0', 'USD/ano', 0),
    ('Flujos (media anual)', 'Cash flow CF', 'USD/ano', 0),
    ('Resultado', 'NPV', 'USD', 0), ('Resultado', 'IRR escalated CF', '%', 2),
    ('Costos nivelados', 'Asset LCOE (Wl)', 'USD/MWh', 2), ('Costos nivelados', 'Grid payments G', 'USD/MWh', 2),
    ('Costos nivelados', 'Export revenue S', 'USD/MWh', 2), ('Costos nivelados', 'Supply LCOE LCOE_s (Wl)', 'USD/MWh', 2),
    ('Costos nivelados', 'Grid-only LCOE 0 (Wl)', 'USD/MWh', 2), ('Costos nivelados', 'V = LCOE0 - LCOE_s', 'USD/MWh', 2),
]
out = []
for grupo, k, u, dec in filas:
    a, b = base.get(k), nuevo.get(k)
    dif = b - a if isinstance(a, float) and isinstance(b, float) else ''
    rel = 100 * dif / a if isinstance(dif, float) and abs(a) > 1e-9 else ''
    out.append([grupo, k, u, a, b, dif, rel, dec])

with open(f'comparacion_{CONJ}{SUF}_vs_2024.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['Grupo', 'Variable', 'Unidad', 'Ano sintetico 2024', f'Cronologico {CONJ}', 'Diferencia', 'Diferencia %'])
    for r in out:
        w.writerow(r[:7])

fmt = lambda v, d: f'{v:,.{d}f}' if isinstance(v, float) else str(v)
lineas = [f'# Dimensionamiento: ano sintetico 2024 frente a datos cronologicos ({CONJ})', '',
          f'Estado del modelo: sintetico = {base.get("Status")}; cronologico = {nuevo.get("Status")} '
          f'({int(nuevo.get("Years", 0))} anos). Valores anuales: media de los anos. Precios en EUR de 2024.', '',
          '| Grupo | Variable | Unidad | Sintetico 2024 | Cronologico | Diferencia | % |', '|---|---|---|---:|---:|---:|---:|']
for g, k, u, a, b, dif, rel, d in out:
    lineas.append(f'| {g} | {k} | {u} | {fmt(a, d)} | {fmt(b, d)} | {fmt(dif, d)} | {fmt(rel, 1)} |')
try:
    py = pd.read_csv(f'results_by_year_multianual_{CONJ}_{MODO}.csv')
    lineas += ['', '## Resultados por ano con el diseno comun', '',
               '| Ano | PV kWh | Compra kWh | Compra P1-P5 kWh | Max compra P1-P5 kW | Spot EUR2024/MWh | LCOE_s | LCOE_0 |',
               '|---|---:|---:|---:|---:|---:|---:|---:|']
    for _, r in py.iterrows():
        lineas.append(f'| {int(r.Year)} | {r["PV generated kWh"]:,.0f} | {r["Bought kWh"]:,.0f} | {r["Bought in P1-P5 kWh"]:,.0f} | '
                      f'{r["Max purchase P1-P5 kW"]:,.0f} | {r["Mean spot EUR2024/MWh"]:,.1f} | {r["LCOE_s USD/MWh"]:,.1f} | {r["LCOE0 USD/MWh"]:,.1f} |')
except FileNotFoundError:
    pass
open(f'comparacion_{CONJ}{SUF}_vs_2024.md', 'w').write('\n'.join(lineas) + '\n')
print('\n'.join(lineas))
