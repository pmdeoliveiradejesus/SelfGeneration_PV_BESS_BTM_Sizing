"""Battery charge sources and export share from an hourly solution file (Section 'A different plant' of the paper).
Hourly files are written when pvbess_multianual.py runs without --sin-horario, e.g.
  python pvbess_multianual.py futuro_tmy --cronologico --excesos=l1 --deg=lin --cbess=125
  python pvbess_multianual.py 17years --excesos=l1 --deg=lin --cbess=125 --tag=cbess125
Usage: python analizar_despacho.py solution_futuro_tmy_excl1_deg_crono_gurobi.csv.gz solution_17years_excl1_deg_cbess125_gurobi.csv.gz
PV serves the 1 MW load first; the PV surplus charges the battery; the rest of the charge comes from the grid."""
import sys
import numpy as np, pandas as pd

LOAD = 1000.0  # kW, flat data-center load
for f in sys.argv[1:]:
    d = pd.read_csv(f)
    years = len(d) / 8760
    pc, pd_, ps, pv, lam = d['Pc'], d['Pd'], d['Ps'], d['Ppv'], d['SpotPrice']
    pv_to_bat = np.minimum(np.maximum(pv - LOAD, 0), pc)
    grid_to_bat = pc - pv_to_bat
    w = grid_to_bat > 1
    print(f'{f}\n  charge {pc.sum()/years/1e3:,.0f} MWh/yr: PV {100*pv_to_bat.sum()/pc.sum():.1f} %, grid {100*grid_to_bat.sum()/pc.sum():.1f} %'
          f'\n  mean price of grid charging {1000*(lam[w]*grid_to_bat[w]).sum()/max(grid_to_bat[w].sum(), 1):.1f} EUR/MWh'
          f'\n  mean price at discharge {1000*(lam*pd_).sum()/pd_.sum():.1f} EUR/MWh'
          f'\n  share of discharge exported {100*np.minimum(ps, pd_).sum()/pd_.sum():.1f} %')
