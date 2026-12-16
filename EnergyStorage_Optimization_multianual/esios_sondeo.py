"""Sondeo de indicadores e-sios para encontrar el precio del mercado diario 2005-2017.
Uso: python esios_sondeo.py            (lista indicadores con 'precio' y 'diario'/'spot' y prueba candidatos)
     python esios_sondeo.py 600 805    (prueba solo esos indicadores)
No imprime el token."""
import os, sys, requests

Q = ' \t\r\n"\'“”‘’'
token = os.environ.get('ESIOS_TOKEN') or open('esios_token.txt', encoding='utf-8').read()
token = token.strip(Q)
H = {'Accept': 'application/json; application/vnd.esios-api-v1+json',
     'Content-Type': 'application/json', 'x-api-key': token}
B = 'https://api.esios.ree.es'

cands = [int(a) for a in sys.argv[1:]]
if not cands:
    r = requests.get(f'{B}/indicators', headers=H, timeout=(10, 60))
    print('Listado de indicadores: status', r.status_code)
    inds = r.json().get('indicators', []) if r.ok else []
    claves = ('diario', 'spot', 'omie', 'marginal', 'daily')
    for i in inds:
        n = i.get('name', '')
        if 'precio' in n.lower() and any(k in n.lower() for k in claves):
            print(f"  {i['id']:>6}  {n}")
            cands.append(i['id'])
    cands = sorted(set(cands) | {600, 805, 10211, 1001})

print('\nPrueba: 15-ene de cada ano (valores, zonas, primer valor)')
for ind in cands:
    fila = []; nombre = ''; zonas = []
    for y in (2005, 2008, 2010, 2012, 2014, 2015, 2016, 2018):
        p = {'start_date': f'{y}-01-15T00:00:00', 'end_date': f'{y}-01-15T23:59:59',
             'time_trunc': 'hour'}
        try:
            r = requests.get(f'{B}/indicators/{ind}', headers=H, params=p, timeout=(10, 60))
            if not r.ok:
                fila.append(f'{y}:http{r.status_code}'); continue
            j = r.json()['indicator']; v = j.get('values', [])
            zonas = sorted({x.get('geo_name', '?') for x in v})
            v1 = v[0]['value'] if v else None
            fila.append(f'{y}:{len(v)}' + (f'({v1:.2f})' if v1 is not None else ''))
            nombre = j.get('name', '')
        except Exception as e:
            fila.append(f'{y}:err')
    print(f'{ind:>6} {nombre[:60]!r}\n        ' + '  '.join(fila) + f'\n        zonas (2018): {zonas}')
