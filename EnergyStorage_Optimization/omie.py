# -*- coding: utf-8 -*-
"""
Created on Mon Dec 14 21:46:03 2026

@author: usuario
"""

from io import BytesIO
import zipfile
import pandas as pd
import requests

years = range(2005, 2024)
frames = []

for y in years:
  # Ajusta la URL si OMIE usa otro nombre de archivo anual para ese año
  url = f"https://www.omie.es/es/file-download?parents%5B0%5D=marginalpdbc&filename=marginalpdbc_{y}.zip"
  r = requests.get(url, timeout=30)
  if r.status_code == 200 and r.content[:2] == b"PK":
    with zipfile.ZipFile(BytesIO(r.content)) as zf:
      for name in sorted(zf.namelist()):
        # Los ficheros de OMIE suelen llevar cabecera informativa y separador ';'
        df_day = pd.read_csv(
            zf.open(name),
            sep=";",
            skiprows=1,
            header=None,
            engine="python",
            skipfooter=1,
        )
        frames.append(df_day)
    print(f"Descargado y leído año {y}")
  else:
    print(
        f"Aviso año {y}: status={r.status_code} (revisar nombre de fichero en"
        " OMIE)"
    )

if frames:
  df_all = pd.concat(frames, ignore_index=True)
  df_all.to_csv("omie_spot_espana_2005_2023_raw.csv", index=False)
  print("Guardado CSV consolidado con", len(df_all), "filas.")