#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Builds the input sets of the factorial decomposition and the single-year runs from the existing
'publicado' (synthetic 2024) and '17years' (2007-2023) files:
  sint17      averaged PV profile (synthetic year) repeated 17 times + 17-year prices and calendar
  pv17_p2024  17 real PV years + 2024 prices and 2024 calendar repeated 17 times
  15years     17 years without 2021 and 2022
  y2007 ... y2023   each real year alone (Y = 1)
  17years_aj  17 years with the Iberian gas-cap adjustment (RD-L 10/2022) added to the purchase price
              of 2022-2023 (needs ajuste_iberico_2022_2023.csv from esios_descarga.py, indicator 1908, free-market consumers)
  yA_B        consecutive real years A..B (e.g. y2007_2015 for the out-of-sample test)
Usage: python construir_factorial.py [all|sint17|pv17_p2024|15years|anos|17years_aj|rango:A-B]
"""
import sys, os
import numpy as np
import pandas as pd

QUE = sys.argv[1] if len(sys.argv) > 1 else 'all'
NAMES = {'lambda': ('lambda_spain_localtime{}.inc', 'Table data(t,*)\n\tlambda\n'),
         'psi': ('psi{}.inc', 'Table data2(t,*)\n\tpsi\n'),
         'Plu': ('PluDataCenter{}.inc', 'Table data4(t,*)\n\tPlu\n'),
         'Ppvu': ('PpvuMadridSarah20052023_localtime{}.inc', 'Table data3(t,*)\n\tPpvu\n'),
         'periodo': ('periodo{}.inc', '')}
YEARS = list(range(2007, 2024))


def fname(k, s):
    pat = NAMES[k][0]
    if s == 'publicado':
        return pat.format('')
    return pat.format(s if k == 'Ppvu' else '_' + s)


def read_inc(path):
    import re
    txt = open(path, encoding='utf-8').read().replace('\r', '\n')
    pairs = re.findall(r'^\s*t(\d+)\s+([-0-9.Ee+]+)', txt, re.M)
    v = np.zeros(max(int(k) for k, _ in pairs))
    for k, x in pairs:
        v[int(k) - 1] = float(x)
    return v


def write_inc(k, s, v):
    with open(fname(k, s), 'w', encoding='utf-8') as f:
        f.write(NAMES[k][1])
        if k == 'periodo':
            f.write(''.join(f't{j + 1} {int(x)}\n' for j, x in enumerate(v)))
        else:
            f.write(''.join(f't{j + 1}\t{x:.8f}\n' for j, x in enumerate(v)))


P = {k: read_inc(fname(k, 'publicado')) for k in NAMES}
M = {k: read_inc(fname(k, '17years')) for k in NAMES}
assert all(len(v) == 8760 for v in P.values()) and all(len(v) == 17 * 8760 for v in M.values())
sl = lambda y: slice((y - 2007) * 8760, (y - 2006) * 8760)

if QUE in ('all', 'sint17'):
    for k in NAMES:
        write_inc(k, 'sint17', np.tile(P['Ppvu'], 17) if k == 'Ppvu' else M[k])
    print('sint17: averaged PV + 17-year prices')
if QUE in ('all', 'pv17_p2024'):
    for k in NAMES:
        write_inc(k, 'pv17_p2024', M['Ppvu'] if k == 'Ppvu' else np.tile(P[k], 17))
    print('pv17_p2024: 17 PV years + 2024 prices and calendar')
if QUE in ('all', '15years'):
    keep = np.concatenate([np.arange(8760) + (y - 2007) * 8760 for y in YEARS if y not in (2021, 2022)])
    for k in NAMES:
        write_inc(k, '15years', M[k][keep])
    print('15years: without 2021-2022')
if QUE in ('all', 'anos'):
    for y in YEARS:
        for k in NAMES:
            write_inc(k, f'y{y}', M[k][sl(y)])
    print('y2007 ... y2023')
if QUE.startswith('rango:'):
    a_, b_ = map(int, QUE.split(':')[1].split('-'))
    keep = np.concatenate([np.arange(8760) + (y - 2007) * 8760 for y in range(a_, b_ + 1)])
    for k in NAMES:
        write_inc(k, f'y{a_}_{b_}', M[k][keep])
    print(f'y{a_}_{b_}: {b_ - a_ + 1} years')
if QUE in ('all', '17years_aj') and os.path.exists('ajuste_iberico_2022_2023.csv'):
    # hourly adjustment (EUR/MWh nominal) -> 2024 EUR/kWh, added to psi (paid on purchases only)
    IPC = {2022: 91.5, 2023: 94.8, 2024: 97.4}
    a = pd.read_csv('ajuste_iberico_2022_2023.csv').iloc[:, :6]
    a.columns = ['ano', 'mes', 'dia', 'periodo', 'pt', 'adj']
    a = a[~((a.mes == 2) & (a.dia == 29))]
    psi = M['psi'].copy()
    for y in (2022, 2023):
        g = a[a.ano == y]
        # align by local date and period order with the 17-year local-time index
        idx = pd.date_range(f'{y}-01-01', f'{y + 1}-01-01', freq='h', tz='Europe/Madrid', inclusive='left')
        idx = idx[~((idx.month == 2) & (idx.day == 29))]
        loc = pd.DataFrame({'d': idx.date})
        loc['periodo'] = loc.groupby('d').cumcount() + 1
        loc['mes'] = [d.month for d in loc.d]; loc['dia'] = [d.day for d in loc.d]
        mm = loc.merge(g, on=['mes', 'dia', 'periodo'], how='left')['adj'].fillna(0).to_numpy()
        assert len(mm) == 8760, len(mm)
        psi[sl(y)] += mm * IPC[2024] / IPC[y] / 1000
        print(f'{y}: mean adjustment {mm.mean():.2f} EUR/MWh nominal, hours with adjustment {int((mm > 0).sum())}')
    for k in NAMES:
        write_inc(k, '17years_aj', psi if k == 'psi' else M[k])
    print('17years_aj written')
elif QUE in ('all', '17years_aj'):
    print('17years_aj: missing ajuste_iberico_2022_2023.csv (run: python esios_descarga.py 2022 2023 1908 ajuste_iberico_2022_2023.csv)')
