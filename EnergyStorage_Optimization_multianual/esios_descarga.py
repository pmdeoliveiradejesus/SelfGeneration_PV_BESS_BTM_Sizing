# -*- coding: utf-8 -*-
"""
Descarga el precio horario del mercado diario en Espana desde la API de REE (e-sios),
indicador 600 ("Precio mercado SPOT Diario"), y lo agrega a omie_spot_espana_2005_2023_raw.csv
con el mismo formato que omie_descarga.py: ano, mes, dia, periodo, precio_PT, precio_ES (EUR/MWh).

El token es personal: guardelo en un archivo esios_token.txt en esta carpeta (una sola linea,
solo el token) o en la variable de entorno ESIOS_TOKEN. No lo copie en el codigo ni lo suba a
GitHub (esios_token.txt ya debe quedar fuera del repositorio).

Uso:
  python esios_descarga.py 2005 2017          # anos a bajar
  python esios_descarga.py 2005 2017 600      # tercer argumento: otro indicador
  python esios_descarga.py 2014 2017 805 esios805.csv   # cuarto: otro CSV de salida (validacion)
  python esios_descarga.py 2005 2013 805      # 805 = precio medio componente mercado diario (Peninsula), desde ~2008

Notas:
  - Se pide mes a mes, agregado por hora (time_trunc=hour), y se filtra la zona Espana.
  - El periodo 1..23/24/25 de cada dia se asigna por orden horario en hora oficial, igual que OMIE.
  - Los anos que ya esten en el CSV se reemplazan por lo que devuelva e-sios.
  - Al final muestra, por ano, dias completos y precio medio: revise que no falten anos.
"""
import os, sys, time, datetime as dt, calendar
import pandas as pd
import requests

Y0 = int(sys.argv[1]) if len(sys.argv) > 1 else 2005
Y1 = int(sys.argv[2]) if len(sys.argv) > 2 else 2017
IND = int(sys.argv[3]) if len(sys.argv) > 3 else 600
SALIDA_ARG = sys.argv[4] if len(sys.argv) > 4 else None
SALIDA = 'omie_spot_espana_2005_2023_raw.csv'
if SALIDA_ARG: SALIDA = SALIDA_ARG

token = os.environ.get('ESIOS_TOKEN')
Q = ' \t\r\n"\'\u201c\u201d\u2018\u2019'
if not token and os.path.exists('esios_token.txt'):
    token = open('esios_token.txt', encoding='utf-8').read().strip(Q)
if token:
    token = token.strip(Q)
if not token:
    sys.exit('Falta el token: cree esios_token.txt con el token que le llego por correo.')

H = {'Accept': 'application/json; application/vnd.esios-api-v1+json',
     'Content-Type': 'application/json', 'x-api-key': token}
URL = f'https://api.esios.ree.es/indicators/{IND}'

filas = []
for y in range(Y0, Y1 + 1):
    n_y = 0
    for m in range(1, 13):
        ini = f'{y}-{m:02d}-01T00:00:00'
        fin = f'{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}T23:59:59'
        params = {'start_date': ini, 'end_date': fin, 'time_trunc': 'hour', 'time_agg': 'average'}
        for intento in range(3):
            try:
                r = requests.get(URL, headers=H, params=params, timeout=(10, 60))
                break
            except requests.RequestException as ex:
                print(f'  {y}-{m:02d}: {type(ex).__name__}, reintento', flush=True); time.sleep(5)
        else:
            sys.exit('Sin respuesta de e-sios.')
        if r.status_code in (401, 403):
            sys.exit(f'e-sios rechaza el token (status {r.status_code}). Revise esios_token.txt.')
        if r.status_code != 200:
            print(f'  {y}-{m:02d}: status {r.status_code}: {r.text[:150]}', flush=True); continue
        vals = r.json()['indicator']['values']
        if y == Y0 and m == 1 and vals:   # mostrar las zonas que trae el indicador, para verificar el filtro
            zonas = sorted({(v.get('geo_id'), v.get('geo_name')) for v in vals})
            print(f'Zonas del indicador {IND}: {zonas}', flush=True)
        # Zona: Espana (indicador 600) o Peninsula (indicadores 805, 792...: precio marginal espanol)
        es = [v for v in vals if 'espa' in str(v.get('geo_name', '')).lower()]
        if not es:
            es = [v for v in vals if 'pen' in str(v.get('geo_name', '')).lower()]
        if es and m == 1:
            print(f"  {y}: zona usada {es[0].get('geo_name')}", flush=True)
        for v in es:
            t_loc = pd.Timestamp(v['datetime'])                     # con desfase horario oficial
            filas.append((t_loc.tz_convert('Europe/Madrid'), float(v['value'])))
        n_y += len(es)
        time.sleep(0.3)
    print(f'{y}: {n_y} horas de Espana', flush=True)

if not filas:
    sys.exit(f'El indicador {IND} no trae datos para {Y0}-{Y1}; no se modifico {SALIDA}.')
d = pd.DataFrame(filas, columns=['t', 'precio_ES']).drop_duplicates('t').sort_values('t')
d['fecha'] = d['t'].dt.date
d['periodo'] = d.groupby('fecha').cumcount() + 1
d['ano'] = d['t'].dt.year; d['mes'] = d['t'].dt.month; d['dia'] = d['t'].dt.day
d['precio_PT'] = float('nan')
nuevo = d[['ano', 'mes', 'dia', 'periodo', 'precio_PT', 'precio_ES']]

if os.path.exists(SALIDA):
    viejo = pd.read_csv(SALIDA).iloc[:, :6]
    viejo.columns = nuevo.columns
    viejo = viejo[~viejo['ano'].isin(nuevo['ano'].unique())]
    nuevo = pd.concat([viejo, nuevo], ignore_index=True)
k = ['ano', 'mes', 'dia', 'periodo']
nuevo = nuevo.drop_duplicates(k).sort_values(k)

print('\nControl por ano (filas, dias, dias con 23/25 periodos, precio medio Espana EUR/MWh nominal):')
for y, g in nuevo.groupby('ano'):
    per_dia = g.groupby(['mes', 'dia']).size()
    esperados = 366 if calendar.isleap(int(y)) else 365
    raros = per_dia[~per_dia.isin([23, 24, 25])]
    print(f'  {y}: {len(g)} filas, {len(per_dia)}/{esperados} dias, {(per_dia == 23).sum()}/{(per_dia == 25).sum()}, '
          f'{g.precio_ES.mean():.2f}' + (f'  DIAS INCOMPLETOS: {len(raros)}' if len(raros) else ''))
nuevo.to_csv(SALIDA, index=False)
print(f'\nGuardado {SALIDA} con {len(nuevo)} filas.')
