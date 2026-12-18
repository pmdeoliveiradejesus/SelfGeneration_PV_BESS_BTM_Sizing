# -*- coding: utf-8 -*-
"""Prueba rapida: que responde OMIE para el zip anual y para un fichero diario.
Uso: python omie_diagnostico.py      (tarda menos de 1 minuto)"""
import time, requests

URLS = [
    'https://www.omie.es/es/file-download?parents%5B0%5D=marginalpdbc&filename=marginalpdbc_2019.zip',
    'https://www.omie.es/es/file-download?parents%5B0%5D=marginalpdbc&filename=marginalpdbc_2010.zip',
    'https://www.omie.es/es/file-download?parents%5B0%5D=marginalpdbc&filename=marginalpdbc_20100105.1',
    'https://www.omie.es/en/file-download?parents%5B0%5D=marginalpdbc&filename=marginalpdbc_20100105.1',
    'https://www.omie.es/es/file-download?parents%5B0%5D=marginalpdbc&filename=marginalpdbc_20230105.1',
]
H = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
                   '(KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
for u in URLS:
    t0 = time.time()
    try:
        r = requests.get(u, headers=H, timeout=20)
        print(f'\n{u}\n  status {r.status_code}, {len(r.content)} bytes, {time.time() - t0:.1f} s, '
              f'tipo {r.headers.get("Content-Type")}')
        print('  inicio:', r.content[:120])
    except Exception as ex:
        print(f'\n{u}\n  ERROR {type(ex).__name__}: {ex} ({time.time() - t0:.1f} s)')
