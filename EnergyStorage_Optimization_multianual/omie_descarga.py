# -*- coding: utf-8 -*-
"""
Descarga los precios marginales horarios del mercado diario de OMIE (marginalpdbc) y los
guarda en omie_spot_espana_2005_2023_raw.csv, el archivo que lee
construir_entradas_multianual.py.

Reparaciones respecto a omie.py:
  1. Si el zip anual no existe o no se descarga, baja los ficheros diarios
     marginalpdbc_AAAAMMDD.1 (y prueba las versiones .2 y .3 si la .1 no existe).
  2. Dos intentos con tiempo de espera de 30 s, mensajes de avance y cabecera User-Agent de navegador
     (OMIE rechaza a veces las peticiones sin ella).
  3. Guarda cada fichero descargado en omie_cache/, para que una nueva ejecucion solo baje
     lo que falta.
  4. Lee cada linea sin suponer el numero de columnas: ano;mes;dia;periodo;precio PT;precio ES.
     En los ficheros con un solo precio (anteriores al mercado iberico conjunto), ese precio
     se toma como el de Espana. Ignora la cabecera MARGINALPDBC y la linea final '*'.
  5. Elimina filas repetidas y comprueba que cada dia tenga 23, 24 o 25 periodos y que no
     falten dias.

Uso:  python omie_descarga.py              # 2005-2023
      python omie_descarga.py 2005 2017    # solo esos anos (se agregan al CSV existente)
"""
import os, sys, time, zipfile, datetime as dt
from io import BytesIO
import pandas as pd
import requests

Y0 = int(sys.argv[1]) if len(sys.argv) > 1 else 2005
Y1 = int(sys.argv[2]) if len(sys.argv) > 2 else 2023
SALIDA = 'omie_spot_espana_2005_2023_raw.csv'
CACHE = 'omie_cache'
URL = 'https://www.omie.es/es/file-download?parents%5B0%5D=marginalpdbc&filename={}'
HEADERS = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
                         '(KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
os.makedirs(CACHE, exist_ok=True)
VERBOSE = True                                # muestra por que fallan los 10 primeros ficheros
AVISOS = [0]
sesion = requests.Session()
sesion.headers.update(HEADERS)


def bajar(nombre, binario):
    """Devuelve el contenido del fichero (de la cache o de OMIE) o None si no existe."""
    ruta = os.path.join(CACHE, nombre)
    if os.path.exists(ruta) and os.path.getsize(ruta) > 0:
        return open(ruta, 'rb').read()
    for intento in range(2):
        try:
            r = sesion.get(URL.format(nombre), timeout=(10, 30))
        except requests.RequestException as ex:
            print(f'  {nombre}: {type(ex).__name__}, reintento {intento + 1}', flush=True)
            time.sleep(3)
            continue
        ok = r.status_code == 200 and (r.content[:2] == b'PK' if binario else b'MARGINALPDBC' in r.content[:200].upper())
        if ok:
            open(ruta, 'wb').write(r.content)
            return r.content
        if r.status_code in (404, 400) or (r.status_code == 200 and not ok):
            if VERBOSE and AVISOS[0] < 10:
                AVISOS[0] += 1
                print(f'  {nombre}: status {r.status_code}, no es el fichero esperado; inicio: {r.content[:80]!r}', flush=True)
            return None                       # no existe con ese nombre
        print(f'  {nombre}: status {r.status_code}, reintento', flush=True)
        time.sleep(5)                         # 429, 5xx: esperar y reintentar
    return None


def leer_texto(contenido):
    filas = []
    for linea in contenido.decode('latin-1').splitlines():
        campos = [c.strip() for c in linea.split(';')]
        campos = [c for c in campos if c != '']
        if len(campos) < 5 or not campos[0].isdigit():
            continue                          # cabecera MARGINALPDBC, linea '*', vacias
        try:
            y, m, d, p = (int(c) for c in campos[:4])
            precios = [float(c.replace(',', '.')) for c in campos[4:6]]
        except ValueError:
            continue
        pt, es = (precios[0], precios[1]) if len(precios) == 2 else (precios[0], precios[0])
        filas.append((y, m, d, p, pt, es))
    return filas


filas = []
for y in range(Y0, Y1 + 1):
    print(f'{y}: probando zip anual...', flush=True)
    z = bajar(f'marginalpdbc_{y}.zip', True)
    if z is not None:
        with zipfile.ZipFile(BytesIO(z)) as zf:
            for nombre in sorted(zf.namelist()):
                filas += leer_texto(zf.read(nombre))
        print(f'{y}: zip anual')
        continue
    n_dias, faltan = 0, []
    dia = dt.date(y, 1, 1)
    while dia.year == y:
        contenido = None
        for version in (1, 2, 3):
            contenido = bajar(f'marginalpdbc_{dia:%Y%m%d}.{version}', False)
            if contenido is not None:
                break
        if contenido is None:
            faltan.append(dia.isoformat())
        else:
            filas += leer_texto(contenido); n_dias += 1
        if dia.day == 1:
            print(f'  {dia:%Y-%m}: {n_dias} ficheros diarios bajados hasta ahora, {len(faltan)} no encontrados', flush=True)
            if n_dias == 0 and len(faltan) >= 31:
                print('  Ningun fichero diario en un mes: OMIE no responde como se espera. Revise omie_diagnostico.py.')
                sys.exit(1)
        dia += dt.timedelta(days=1)
        time.sleep(0.2)                       # no saturar el servidor
    print(f'{y}: {n_dias} ficheros diarios' + (f'; NO encontrados: {faltan[:10]}' if faltan else ''))

nuevo = pd.DataFrame(filas, columns=['ano', 'mes', 'dia', 'periodo', 'precio_PT', 'precio_ES'])
if os.path.exists(SALIDA):                    # conservar los anos que ya estaban en el CSV
    viejo = pd.read_csv(SALIDA).iloc[:, :6]
    viejo.columns = nuevo.columns
    viejo = viejo[~viejo['ano'].isin(nuevo['ano'].unique())]
    nuevo = pd.concat([viejo, nuevo], ignore_index=True)
k = ['ano', 'mes', 'dia', 'periodo']
nuevo = nuevo.drop_duplicates(k).sort_values(k)

# Controles: dias completos y periodos por dia
print('\nControl por ano (filas, dias, dias con 23/25 periodos, precio medio Espana EUR/MWh nominal):')
for y, g in nuevo.groupby('ano'):
    per_dia = g.groupby(['mes', 'dia']).size()
    esperados = 366 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 365
    raros = per_dia[~per_dia.isin([23, 24, 25])]
    print(f'  {y}: {len(g)} filas, {len(per_dia)}/{esperados} dias, '
          f'{(per_dia == 23).sum()}/{(per_dia == 25).sum()}, {g.precio_ES.mean():.2f}'
          + (f'  DIAS CON PERIODOS ANOMALOS: {raros.to_dict()}' if len(raros) else ''))
nuevo.to_csv(SALIDA, index=False)
print(f'\nGuardado {SALIDA} con {len(nuevo)} filas.')
