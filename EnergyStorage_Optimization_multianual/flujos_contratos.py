#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Year-by-year levelized flows and contract bounds of a solved design (multi-year model).

For each year y of the chronological series it computes the levelized quantities that the year
would give if every year of the project were like it (USD per MWh of load), using the
definitions of the Utilities Policy manuscript (Table "Reservation prices"):
    LCOE      asset cost (fixed: same equipment every year)
    G_y       grid payments (energy at spot + network term psi, plus capacity charges)
    S_y       export revenue
    X_b,y     spot-indexed part of G_y (lambda on purchases)
    X_0,y     spot-indexed part of LCOE0_y (lambda on the whole load)
    LCOE0_y, LCOE_s,y = LCOE + G_y - S_y, V_y = LCOE0_y - LCOE_s,y
and the floors and ceilings of the three arrangements (no subsidies):
    A. Full-supply PPA: floor LCOE_s,        ceiling LCOE0
    B. On-site PPA:     floor LCOE - S,      ceiling LCOE0 - G
    C. Asset lease:     floor LCOE,          ceiling LCOE0 - G + S
Then, for a contract price fixed at the floor of the average year plus alpha*V (alpha = 0.5 by
default), it gives the year-by-year margin of the developer and saving of the prosumer under each
arrangement, and their mean, standard deviation and worst year: the empirical allocation of spot
price and weather risk. The averages over the years reproduce the summary of the run (check).

Usage:
    python flujos_contratos.py <tag> [alpha]
    e.g. python flujos_contratos.py 17years_MILP_Gurobi_ciclico
reads results_summary_multianual_<tag>.csv and solution_multianual_<tag>.csv, plus psi_<set>.inc
and PluDataCenter_<set>.inc, and writes flujos_contratos_<tag>.csv and flujos_contratos_<tag>.md.
"""
import sys, re, csv
import numpy as np
import pandas as pd

TAG = sys.argv[1] if len(sys.argv) > 1 else '17years_MILP_Gurobi_ciclico'
ALPHA = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
CONJ = TAG.split('_')[0]
FIRST_YEAR = {'5years': 2018, '6years': 2018, '10years': 2014, '16years': 2008, '17years': 2007,
              '19years': 2005, 'publicado': 2024}.get(CONJ, 1)
er = 1.1
kappa = np.array([0, 28.79187, 15.07764, 6.55917, 5.17209, 1.93281, 0.91609]) * er
PmaxF = 1000.0


def read_inc(path):
    txt = open(path, encoding='utf-8').read().replace('\r', '\n')
    pairs = re.findall(r'^\s*t(\d+)\s+([-0-9.Ee+]+)', txt, re.M)
    v = np.zeros(max(int(k) for k, _ in pairs))
    for k, x in pairs:
        v[int(k) - 1] = float(x)
    return v


suf = '' if CONJ == 'publicado' else f'_{CONJ}'
psi = read_inc('psi.inc' if CONJ == 'publicado' else f'psi_{CONJ}.inc')
load = PmaxF * read_inc('PluDataCenter.inc' if CONJ == 'publicado' else f'PluDataCenter_{CONJ}.inc')
summ = {r['Variable']: r['Value'] for r in csv.DictReader(open(f'results_summary_multianual_{TAG}.csv'))}
sol = pd.read_csv(f'solution_multianual_{TAG}.csv')
lam = sol['SpotPrice'].to_numpy(); Pb = sol['Pb'].to_numpy(); Ps = sol['Ps'].to_numpy()
N = len(sol); Y = N // 8760
assert len(psi) == N == len(load)

crf, crfe = float(summ['crf']), float(summ['crfe'])
LCOE = float(summ['Asset LCOE (Wl)'])
CP = float(summ['Capacity charges CP']); CP0 = kappa[1:].sum() * PmaxF
k = lambda x, w: 1000 * crf * x / (crfe * w)          # levelize an annual USD amount per MWh of load

rows = []
for y in range(Y):
    s = slice(y * 8760, (y + 1) * 8760)
    Wl = load[s].sum()
    G = k(er * np.sum((lam[s] + psi[s]) * Pb[s]) + CP, Wl)
    S = k(er * np.sum(lam[s] * Ps[s]), Wl)
    Xb = k(er * np.sum(lam[s] * Pb[s]), Wl)
    X0 = k(er * np.sum(lam[s] * load[s]), Wl)
    L0 = k(er * np.sum((lam[s] + psi[s]) * load[s]) + CP0, Wl)
    rows.append(dict(Year=FIRST_YEAR + y, spot_EUR2024_MWh=1000 * lam[s].mean(), LCOE=LCOE, G=G, S=S,
                     X_b=Xb, X_s=S, X_0=X0, LCOE0=L0, LCOE_s=LCOE + G - S, V=L0 - (LCOE + G - S)))
d = pd.DataFrame(rows)
d['floor_A'], d['ceil_A'] = d.LCOE_s, d.LCOE0
d['floor_B'], d['ceil_B'] = d.LCOE - d.S, d.LCOE0 - d.G
d['floor_C'], d['ceil_C'] = d.LCOE, d.LCOE0 - d.G + d.S

m = d.mean(numeric_only=True)
chk = {'LCOE_s': float(summ['Supply LCOE LCOE_s (Wl)']), 'LCOE0': float(summ['Grid-only LCOE 0 (Wl)']),
       'V': float(summ['V = LCOE0 - LCOE_s'])}
for key, ref in chk.items():
    assert abs(m[key] - ref) < 1e-6 * max(1, abs(ref)) + 1e-6, (key, m[key], ref)

# Fixed contract price per arrangement: floor of the average year + alpha * V of the average year
price = {c: m[f'floor_{c}'] + ALPHA * m.V for c in 'ABC'}
for c in 'ABC':
    d[f'dev_margin_{c}'] = price[c] - d[f'floor_{c}']     # developer: price minus the cost it bears that year
    d[f'pros_saving_{c}'] = d[f'ceil_{c}'] - price[c]     # prosumer: its outside option minus its cost that year

# Total cost borne each year (what each party actually pays), USD/MWh of load
d['pros_cost_A'] = price['A']; d['pros_cost_B'] = price['B'] + d.G; d['pros_cost_C'] = price['C'] + d.G - d.S
d['dev_cost_A'] = d.LCOE + d.G - d.S; d['dev_cost_B'] = d.LCOE - d.S; d['dev_cost_C'] = d.LCOE
d.to_csv(f'flujos_contratos_{TAG}.csv', index=False, float_format='%.4f')

L = [f'# Flujos por año y contratos: {TAG}', '',
     f'Años {FIRST_YEAR}-{FIRST_YEAR + Y - 1}. USD/MWh de carga, nivelados como si todos los años fueran como el año y. '
     f'El promedio reproduce el resumen de la corrida (LCOE_s {m.LCOE_s:.2f}, LCOE0 {m.LCOE0:.2f}, V {m.V:.2f}).', '',
     '| Año | Spot EUR24/MWh | G | S | X_b | X_0 | LCOE0 | LCOE_s | V |', '|---|---|---|---|---|---|---|---|---|']
for _, r in d.iterrows():
    L.append(f'| {int(r.Year)} | {r.spot_EUR2024_MWh:.1f} | {r.G:.1f} | {r.S:.1f} | {r.X_b:.1f} | {r.X_0:.1f} | '
             f'{r.LCOE0:.1f} | {r.LCOE_s:.1f} | {r.V:.1f} |')
L += [f'| **Media** | {m.spot_EUR2024_MWh:.1f} | {m.G:.1f} | {m.S:.1f} | {m.X_b:.1f} | {m.X_0:.1f} | {m.LCOE0:.1f} | {m.LCOE_s:.1f} | {m.V:.1f} |',
      f'| Desv. est. | {d.spot_EUR2024_MWh.std():.1f} | {d.G.std():.1f} | {d.S.std():.1f} | {d.X_b.std():.1f} | {d.X_0.std():.1f} | '
      f'{d.LCOE0.std():.1f} | {d.LCOE_s.std():.1f} | {d.V.std():.1f} |', '',
      f'Asset LCOE (fijo) = {LCOE:.2f}. Correlación entre años de X_b y X_s: {np.corrcoef(d.X_b, d.X_s)[0, 1]:.3f}.', '',
      f'## Reparto del riesgo con precio fijo = piso medio + {ALPHA:.2f}·V', '',
      '| Contrato | Precio | Margen desarrollador: media / desv. / peor año | Ahorro prosumidor: media / desv. / peor año |',
      '|---|---|---|---|']
names = {'A': 'A. PPA de suministro completo', 'B': 'B. PPA en sitio', 'C': 'C. Arrendamiento'}
for c in 'ABC':
    dm, ps_ = d[f'dev_margin_{c}'], d[f'pros_saving_{c}']
    L.append(f'| {names[c]} | {price[c]:.1f} | {dm.mean():.1f} / {dm.std():.1f} / {dm.min():.1f} ({int(d.Year[dm.idxmin()])}) | '
             f'{ps_.mean():.1f} / {ps_.std():.1f} / {ps_.min():.1f} ({int(d.Year[ps_.idxmin()])}) |')
L += ['', '## Costo que paga cada parte cada año (USD/MWh de carga)', '',
      f'Sin proyecto, el prosumidor paga LCOE0: media {m.LCOE0:.1f}, desv. {d.LCOE0.std():.1f}.', '',
      '| Contrato | Prosumidor: media / desv. / máx. | Desarrollador (costo sin el precio): media / desv. / máx. |', '|---|---|---|']
for c in 'ABC':
    pc, dc = d[f'pros_cost_{c}'], d[f'dev_cost_{c}']
    L.append(f'| {names[c]} | {pc.mean():.1f} / {pc.std():.1f} / {pc.max():.1f} | {dc.mean():.1f} / {dc.std():.1f} / {dc.max():.1f} |')
L += ['', 'Desviación estándar entre años (muestra de 17 años, no de trayectorias de 20 años): medida empírica '
      'de quién carga el riesgo de precio y de clima en cada contrato.']
open(f'flujos_contratos_{TAG}.md', 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('\n'.join(L))
