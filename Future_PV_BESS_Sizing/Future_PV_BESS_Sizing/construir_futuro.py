"""Build the 'futuro' input set: project years 2028-2047 (year 0 = 2027; --anios=20 by default).

Prices: hourly day-ahead forecast of Naval, Tipan-Salazar and Yusta (ICREPQ'25), IEA WEO-2023 APS scenario,
taken as constant 2024 euros (to be confirmed by the authors). Weather, load, tariff periods and access tolls:
those of 2023 (latest PVGIS-SARAH3 year), repeated every year, as the forecast itself uses a single weather year.
Usage: python construir_futuro.py "DATOS Y RESULTADOS modelo articulo publicado.xlsx" [--tmy=tmy_....csv]
  --tmy=file  weather of every year = PVGIS-SARAH3 typical meteorological year: each month is taken from the
              2005-2023 hourly PV series (set 19years) for the year PVGIS selected for that month (set futuro_tmy)
"""
import sys
import numpy as np
import pandas as pd
import re

NAMES = {'lambda': ('lambda_spain_localtime{}.inc', 'Table data(t,*)\n\tlambda\n'),
         'psi': ('psi{}.inc', 'Table data2(t,*)\n\tpsi\n'),
         'Plu': ('PluDataCenter{}.inc', 'Table data4(t,*)\n\tPlu\n'),
         'Ppvu': ('PpvuMadridSarah20052023_localtime{}.inc', 'Table data3(t,*)\n\tPpvu\n'),
         'periodo': ('periodo{}.inc', '')}


def fname(k, s):
    return NAMES[k][0].format(s if k == 'Ppvu' else '_' + s)


def read_inc(path):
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

POS = [a for a in sys.argv[1:] if not a.startswith('--')]
XLSX = POS[0] if POS else '../yusta/DATOS Y RESULTADOS modelo articulo publicado.xlsx'
TMY = next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith('--tmy=')), None)
SET = 'futuro_tmy' if TMY else 'futuro'
NY = int(next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith('--anios=')), 20))   # project years
YEARS = list(range(2028, 2028 + NY))                     # operation 2028-2047 for n = 20 (investment in 2027)
df = pd.read_excel(XLSX, sheet_name=1).iloc[:8760]
lam = np.concatenate([df[y].astype(float).to_numpy() / 1000.0 for y in YEARS])   # EUR/MWh -> EUR/kWh
print(f'forecast prices {YEARS[0]}-{YEARS[-1]}: mean {1000 * lam.mean():.1f} EUR/MWh, '
      f'zero hours {100 * (lam <= 0).mean():.1f} %, min {1000 * lam.min():.1f}, max {1000 * lam.max():.1f}')
base = {k: read_inc(fname(k, 'y2023')) for k in ('Plu', 'Ppvu', 'periodo', 'psi')}
assert all(len(v) == 8760 for v in base.values())
if TMY:                                            # month -> source year, from the header of the PVGIS TMY csv
    rows = open(TMY, encoding='utf-8').read().splitlines()
    i0 = rows.index('month,year')
    src = {int(r.split(',')[0]): int(r.split(',')[1]) for r in rows[i0 + 1:i0 + 13]}
    pv19 = read_inc(fname('Ppvu', '19years'))
    assert len(pv19) == 19 * 8760, len(pv19)
    edges = np.cumsum([0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]) * 24
    tmy = np.concatenate([pv19[(src[mo] - 2005) * 8760 + edges[mo - 1]:(src[mo] - 2005) * 8760 + edges[mo]] for mo in range(1, 13)])
    print('TMY months:', src, f'- annual PV {tmy.sum():.0f} kWh/kWp (2023: {base["Ppvu"].sum():.0f})')
    base['Ppvu'] = tmy
for k, v in base.items():
    write_inc(k, SET, np.tile(v, len(YEARS)))
write_inc('lambda', SET, lam)
print(f'written set {SET}:', [fname(k, SET) for k in ('lambda', 'Plu', 'Ppvu', 'periodo', 'psi')])
