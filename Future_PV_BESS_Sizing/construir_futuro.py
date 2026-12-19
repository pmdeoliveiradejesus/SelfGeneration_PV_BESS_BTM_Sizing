"""Build the 'futuro' input set: project years 2028-2047 (year 0 = 2027; --anios=20 by default).

Prices: hourly day-ahead forecast of Naval, Tipan-Salazar and Yusta (ICREPQ'25), IEA WEO-2023 APS scenario,
taken as constant 2024 euros (to be confirmed by the authors). Weather, load, tariff periods and access tolls:
those of 2023 (latest PVGIS-SARAH3 year), repeated every year, as the forecast itself uses a single weather year.
Usage: python construir_futuro.py "DATOS Y RESULTADOS modelo articulo publicado.xlsx" [--tmy=tmy_....csv]
  --tmy=file  weather of every year = PVGIS-SARAH3 typical meteorological year: each month is taken from the
              2005-2023 hourly PV series (set 19years) for the year PVGIS selected for that month (set futuro_tmy)
Variants for the robustness analysis (always with --tmy):
  --pico=f          forecast prices between 19 and 22 h multiplied by f in every year (set futuro_tmy_pico);
                    f = 0.766 corrects the 2024 evening bias (90.2 vs 117.8 EUR/MWh, actual vs forecast)
  --perfil=csv      every forecast hour multiplied by the 2024 ratio actual/forecast of its hour of day
                    (csv: 8760 actual 2024 prices, EUR/MWh; set futuro_tmy_perfil)
  --precios=csv     the actual 2024 prices (8760, EUR/MWh) repeated every year instead of the forecast (set futuro_r2024)
  --tyndp=a.csv,b.csv  second scenario: ENTSO-E TYNDP 2024 National Trends hourly marginal cost of ES00 for 2030 (a)
                    and 2040 (b), climate year 2009: 2028-2029 = 2030, linear interpolation hour by hour 2030-2040,
                    2041-2047 = 2040 (set futuro_tyndp)
  --escalon         with --tyndp: steps instead of interpolation, 2028-2034 = 2030, 2035-2047 = 2040 (suffix _esc)
  --tope=x          prices capped at x EUR/MWh (suffix _tope)
  --pv09            PV output of the 2009 weather year every year instead of the TMY (climate year of TYNDP; suffix _pv09)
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
ARG = lambda k: next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith(f'--{k}=')), None)
PICO, PERFIL, PRECIOS, TYNDP, TOPE = ARG('pico'), ARG('perfil'), ARG('precios'), ARG('tyndp'), ARG('tope')
ESC, PV09 = '--escalon' in sys.argv, '--pv09' in sys.argv
read_csv = lambda p: pd.read_csv(p).iloc[:8760, 0].astype(float).to_numpy()
NY = int(next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith('--anios=')), 20))   # project years
YEARS = list(range(2028, 2028 + NY))                     # operation 2028-2047 for n = 20 (investment in 2027)
df = pd.read_excel(XLSX, sheet_name=1).iloc[:8760]
lam = np.concatenate([df[y].astype(float).to_numpy() / 1000.0 for y in YEARS])   # EUR/MWh -> EUR/kWh
hod = np.tile(np.arange(24), 365 * len(YEARS))
if PICO:
    lam = np.where((hod >= 19) & (hod <= 22), lam * float(PICO), lam); SET += '_pico'
if PERFIL:
    act = read_csv(PERFIL); f24 = df[2024].astype(float).to_numpy()
    h24 = np.arange(8760) % 24
    ratio = np.array([act[h24 == h].mean() / f24[h24 == h].mean() for h in range(24)])
    print('2024 actual/forecast by hour:', np.round(ratio, 2))
    lam = lam * ratio[hod]; SET += '_perfil'
if PRECIOS:
    lam = np.tile(read_csv(PRECIOS) / 1000.0, len(YEARS)); SET = SET.replace('futuro_tmy', 'futuro_r2024')
if TYNDP:
    p30, p40 = (read_csv(p) for p in TYNDP.split(','))
    w = (lambda y: 0.0 if y < 2035 else 1.0) if ESC else (lambda y: min(max((y - 2030) / 10.0, 0.0), 1.0))
    lam = np.concatenate([((1 - w(y)) * p30 + w(y) * p40) / 1000.0 for y in YEARS]); SET = SET.replace('futuro_tmy', 'futuro_tyndp') + ('_esc' if ESC else '')
if TOPE:
    lam = np.minimum(lam, float(TOPE) / 1000.0); SET += '_tope'
print(f'prices {YEARS[0]}-{YEARS[-1]}: mean {1000 * lam.mean():.1f} EUR/MWh, '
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
if PV09:
    pv19 = read_inc(fname('Ppvu', '19years')); base['Ppvu'] = pv19[(2009 - 2005) * 8760:(2010 - 2005) * 8760]; SET += '_pv09'
    print(f'PV of 2009: {base["Ppvu"].sum():.0f} kWh/kWp')
for k, v in base.items():
    write_inc(k, SET, np.tile(v, len(YEARS)))
write_inc('lambda', SET, lam)
print(f'written set {SET}:', [fname(k, SET) for k in ('lambda', 'Plu', 'Ppvu', 'periodo', 'psi')])
