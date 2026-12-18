"""Compara el indicador 805 (esios805.csv) con el precio de mercado diario del CSV principal
(OMIE 2018-2023 + e-sios 600 2014-2017) en los anos comunes. Uso: python validar_805.py"""
import pandas as pd
k = ['ano', 'mes', 'dia', 'periodo']
a = pd.read_csv('omie_spot_espana_2005_2023_raw.csv').iloc[:, :6]; a.columns = k + ['pt', 'es']
b = pd.read_csv('esios805.csv').iloc[:, :6]; b.columns = k + ['pt', 'es805']
m = a.merge(b[k + ['es805']], on=k)
m['dif'] = (m.es805 - m.es).abs()
print('ano  horas  media_600/OMIE  media_805  dif_max  horas_con_dif>0.01')
for y, g in m.groupby('ano'):
    print(f'{y}  {len(g):5d}  {g.es.mean():8.2f}  {g.es805.mean():8.2f}  {g.dif.max():7.3f}  {(g.dif > 0.01).sum()}')
