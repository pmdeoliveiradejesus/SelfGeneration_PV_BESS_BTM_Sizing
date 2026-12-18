#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Construye las entradas horarias multianuales del modelo de dimensionamiento PV + BESS
(De Oliveira-De Jesus et al., J. Energy Storage 180 (2026) 124014) a partir de:

  - 2005_2023_database.xlsx, hoja PVoutput: produccion PV horaria de 1 kWp en Madrid
    (PVGIS-SARAH), 2005-2023. Las marcas de tiempo "YYYYMMDD:HH10" estan en UTC
    (el centro de masa diario de la produccion cae a las 12,4 h todo el ano, que es el
    mediodia solar de Madrid en UTC), aunque la columna se llame Local_time.
  - omie_spot_espana_2005_2023_raw.csv: precios marginales horarios del mercado diario
    de OMIE (columnas ano, mes, dia, periodo, precio Portugal, precio Espana; EUR/MWh
    nominales). OMIE numera los periodos 1..24 en hora oficial peninsular: 23 periodos
    el dia del cambio a horario de verano y 25 el del cambio a horario de invierno.

Escribe, para el conjunto de anos elegido (TAG):
  lambda_spain_localtime_<TAG>.inc   precio spot de Espana, EUR/kWh de 2024 (IPC INE)
  PpvuMadridSarah20052023_localtime<TAG>.inc   produccion PV por kWp (kW/kWp)
  periodo_<TAG>.inc                  periodo tarifario 6.1TD (1..6)
  psi_<TAG>.inc                      peajes y cargos de energia, EUR/kWh de 2024
  PluDataCenter_<TAG>.inc            factor de carga del centro de datos (1)
  validacion_entradas_<TAG>.txt      resumen por ano para revisar los datos

Convenciones (CONVENCION):
  Las tres series son secuencias continuas de instantes desde las 00:00 hora oficial del
  1 de enero (23:00 UTC del 31 de diciembre). Una serie en hora oficial y otra en UTC+1
  fija son la misma secuencia de instantes; solo cambia la hora con que se etiqueta cada
  posicion. Por eso PV, precios y calendario quedan alineados en ambas convenciones, y
  tambien lo estan en el modelo publicado. La convencion solo cambia los festivos:
  'local'     : festivos 6.1TD de la Circular CNMC 3/2020 (6 de enero y 8 festivos
                nacionales de fecha fija). Es la convencion por defecto.
  'publicada' : los 4 festivos del periodo.inc publicado (1 ene, 1 may, 8 dic, 25 dic).
                Con ella, el calendario de 2025 reproduce periodo.inc hora a hora.

En ambas convenciones se elimina el 29 de febrero de los anos bisiestos, para que cada
ano tenga 8 760 horas, como en el modelo publicado.

Uso:
  python construir_entradas_multianual.py 19years        # 2005-2023
  python construir_entradas_multianual.py 6years         # 2018-2023
  python construir_entradas_multianual.py 10years        # 2014-2023 (OMIE + e-sios 600)
  python construir_entradas_multianual.py 16years        # 2008-2023 (con e-sios 805 para 2008-2013)
  python construir_entradas_multianual.py 5years         # 2018-2022
  python construir_entradas_multianual.py 19years publicada
"""
import sys, datetime as dt
import numpy as np
import pandas as pd

TAGS = {'19years': list(range(2005, 2024)), '17years': list(range(2007, 2024)), '16years': list(range(2008, 2024)), '10years': list(range(2014, 2024)), '6years': list(range(2018, 2024)), '5years': list(range(2018, 2023))}
TAG = sys.argv[1] if len(sys.argv) > 1 else '19years'
CONVENCION = sys.argv[2] if len(sys.argv) > 2 else 'local'
YEARS = TAGS[TAG]
SUF = TAG if CONVENCION == 'local' else f'{TAG}_publicada'

XLSX = '2005_2023_database.xlsx'
OMIE = 'omie_spot_espana_2005_2023_raw.csv'

# IPC general de Espana, media anual, base 2025 = 100 (INE). Fuente: INE, Indice de Precios
# de Consumo, base 2025, serie general nacional, indices medios anuales (actualizacion
# 13/02/2026). Factor de paso a euros de 2024 = IPC_2024 / IPC_ano.
IPC = {2005: 65.9, 2006: 68.2, 2007: 70.1, 2008: 73.0, 2009: 72.8, 2010: 74.1, 2011: 76.4,
       2012: 78.3, 2013: 79.4, 2014: 79.3, 2015: 78.9, 2016: 78.7, 2017: 80.3, 2018: 81.6,
       2019: 82.2, 2020: 81.9, 2021: 84.4, 2022: 91.5, 2023: 94.8, 2024: 97.4}

# Tarifa 6.1TD de 2024 (EUR/kWh) por periodo: peajes y cargos de energia, los mismos del
# modelo publicado (psi.inc es constante dentro de cada periodo).
PSI = {1: 0.07203449, 2: 0.05121824, 3: 0.03198835, 4: 0.02219065, 5: 0.02107437, 6: 0.02282051}

# Calendario 6.1TD (peninsula), Circular CNMC 3/2020: temporada por mes y franjas.
SEASON = {1: 'A', 2: 'A', 7: 'A', 12: 'A', 3: 'MA', 11: 'MA', 6: 'M', 8: 'M', 9: 'M', 4: 'B', 5: 'B', 10: 'B'}
PER = {'A': (1, 2), 'MA': (2, 3), 'M': (3, 4), 'B': (4, 5)}   # (punta, llano)
# Periodo 6 todo el dia: sabados, domingos, 6 de enero y festivos nacionales de fecha fija
# no sustituibles. Edite la lista si usa otra interpretacion.
HOLIDAYS_CNMC = [(1, 1), (1, 6), (5, 1), (8, 15), (10, 12), (11, 1), (12, 6), (12, 8), (12, 25)]
HOLIDAYS_PUBLICADA = [(1, 1), (5, 1), (12, 8), (12, 25)]


def periodo_hora(day, h, holidays):
    """day: fecha (datetime.date); h: hora de inicio en el reloj usado (0..23)."""
    if day.weekday() >= 5 or (day.month, day.day) in holidays or h < 8:
        return 6
    punta, llano = PER[SEASON[day.month]]
    return punta if (9 <= h < 14 or 18 <= h < 22) else llano


def indice_horas(year):
    """Horas del ano en el reloj de la convencion elegida, sin el 29 de febrero."""
    tz = 'Europe/Madrid' if CONVENCION == 'local' else 'Etc/GMT-1'   # Etc/GMT-1 = UTC+1 fijo
    idx = pd.date_range(f'{year}-01-01', f'{year + 1}-01-01', freq='h', tz=tz, inclusive='left')
    return idx[~((idx.month == 2) & (idx.day == 29))]


def leer_pv():
    d = pd.read_excel(XLSX, sheet_name='PVoutput').dropna(subset=['kW'])
    ts = pd.to_datetime(d['Local_time'].astype(str).str[:11], format='%Y%m%d:%H', utc=True)
    s = pd.Series(d['kW'].to_numpy(float), index=ts)
    assert s.index.is_unique, 'horas PV repetidas'
    return s


def leer_omie():
    d = pd.read_csv(OMIE)
    d = d.iloc[:, :6]
    d.columns = ['y', 'm', 'd', 'periodo', 'p_pt', 'p_es']
    d = d.dropna(subset=['y', 'm', 'd', 'periodo', 'p_es'])
    d[['y', 'm', 'd', 'periodo']] = d[['y', 'm', 'd', 'periodo']].astype(int)
    # Filas repetidas (p. ej. el 4 de julio de 2018 aparece dos veces en la descarga):
    # se eliminan si los precios coinciden; si no coinciden, se detiene.
    k = ['y', 'm', 'd', 'periodo']
    rep = d[d.duplicated(k, keep=False)]
    if len(rep):
        assert (rep.groupby(k)['p_es'].nunique() == 1).all(), 'filas repetidas con precios distintos'
        print(f'OMIE: se eliminan {len(rep) // 2} filas repetidas con precios identicos')
        d = d.drop_duplicates(k)
    return d.sort_values(k)


def main():
    pv = leer_pv()
    omie = leer_omie()
    anos_precios = sorted(omie['y'].unique())
    faltan = [y for y in YEARS if y not in anos_precios]
    holidays = HOLIDAYS_CNMC if CONVENCION == 'local' else HOLIDAYS_PUBLICADA

    lam, ppv, per, log = [], [], [], []
    for y in YEARS:
        idx = indice_horas(y)
        # PV: valor medido en la hora UTC que corresponde a cada hora del reloj
        pv_y = pv.reindex(idx.tz_convert('UTC')).to_numpy()
        n_nan = int(np.isnan(pv_y).sum())
        pv_y = np.nan_to_num(pv_y, nan=0.0)   # solo la primera hora de 2005 (noche) falta
        # Calendario sobre el mismo reloj
        # el periodo se asigna con la hora oficial de cada instante
        loc = idx.tz_convert('Europe/Madrid')
        per_y = [periodo_hora(t.date(), t.hour, holidays) for t in loc]
        # Precios: OMIE en hora oficial; se asignan dia a dia por orden de periodo
        if y not in faltan:
            o = omie[omie.y == y]
            o = o[~((o.m == 2) & (o.d == 29))]
            if CONVENCION == 'local':
                horas_dia = pd.Series(1, index=idx).groupby(idx.date).size()
                per_dia = o.groupby(['m', 'd']).size()
                assert len(horas_dia) == len(per_dia), f'{y}: numero de dias distinto'
                dif = [(k, a, b) for k, a, b in zip(horas_dia.index, horas_dia.values, per_dia.values) if a != b]
                assert not dif, f'{y}: dias con horas distintas entre reloj y OMIE: {dif[:5]}'
            lam_y = o['p_es'].to_numpy(float)
            assert len(lam_y) == len(idx), f'{y}: {len(lam_y)} precios para {len(idx)} horas'
            factor = IPC[2024] / IPC[y]
            lam.append(lam_y * factor / 1000.0)     # EUR/MWh nominal -> EUR/kWh de 2024
            precio_txt = f'{lam_y.mean():7.2f} nominal, {lam_y.mean() * factor:7.2f} EUR2024 (x{factor:.3f})'
        else:
            precio_txt = 'SIN PRECIOS OMIE'
        ppv.append(pv_y); per.append(per_y)
        dias23 = int((pd.Series(1, index=idx).groupby(idx.date).size() == 23).sum())
        dias25 = int((pd.Series(1, index=idx).groupby(idx.date).size() == 25).sum())
        log.append(f'{y}: {len(idx)} h, dias de 23/25 h: {dias23}/{dias25}, PV {pv_y.sum():7.1f} kWh/kWp '
                   f'(horas PV faltantes rellenadas con 0: {n_nan}), precio medio {precio_txt}, '
                   f'horas por periodo P1..P6: {np.bincount(per_y, minlength=7)[1:].tolist()}')

    ppv = np.concatenate(ppv); per = np.concatenate(per)
    psi = np.array([PSI[p] for p in per])
    n = len(per)

    def escribir(nombre, cabecera, columna, valores, fmt):
        with open(nombre, 'w') as f:
            f.write(f'{cabecera}\n\t{columna}\n')
            for t, v in enumerate(valores, start=1):
                f.write(f't{t}\t{fmt.format(v)}\n')
            f.write(';\n')

    escribir(f'PpvuMadridSarah20052023_localtime{SUF}.inc', 'Table data3(t,*)', 'Ppvu', ppv, '{:.9f}')
    escribir(f'psi_{SUF}.inc', 'Table data2(t,*)', 'psi', psi, '{:.8f}')
    escribir(f'PluDataCenter_{SUF}.inc', 'Table data4(t,*)', 'Plu', np.ones(n), '{:.3f}')
    with open(f'periodo_{SUF}.inc', 'w') as f:
        for t, p in enumerate(per, start=1):
            f.write(f't{t} {p}\n')
    if not faltan:
        lam = np.concatenate(lam)
        assert len(lam) == n
        escribir(f'lambda_spain_localtime_{SUF}.inc', 'Table data(t,*)', 'lambda', lam, '{:.8f}')
    with open(f'validacion_entradas_{SUF}.txt', 'w') as f:
        f.write(f'Conjunto {TAG}, convencion {CONVENCION}: {len(YEARS)} anos, {n} horas\n')
        f.write('\n'.join(log) + '\n')
        if faltan:
            f.write(f'\nFALTAN PRECIOS OMIE de los anos {faltan}: no se escribio lambda_spain_localtime_{SUF}.inc.\n'
                    'Complete omie_spot_espana_2005_2023_raw.csv con omie_descarga.py y vuelva a correr este script.\n')
    print(open(f'validacion_entradas_{SUF}.txt').read())


if __name__ == '__main__':
    main()
