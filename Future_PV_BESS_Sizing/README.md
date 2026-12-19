# Future_PV_BESS_Sizing

Code and data for:

P. M. De Oliveira-De Jesus, J. M. Yusta, *Sizing behind-the-meter solar and storage for a duck-curve future: a multi-year optimization with forecast Spanish electricity prices for 2027-2047* (in preparation for Applied Energy).

A 1 MW data center in Madrid sizes a PV array, a battery and the contracted power of each period of the Spanish tariff 6.1TD. The model is the multi-year MILP of the folder `EnergyStorage_Optimization_multianual` with a chronological mode (`--cronologico`):
- project year k = 1..20 uses the forecast prices of year 2027 + k (investment in 2027, operation 2028-2047);
- each year is weighted by its present-value factor (1+e)^(k-1)/(1+i)^k;
- PV and battery capacities degrade exactly year by year.

## Data
- **Prices:** hourly day-ahead forecast of Naval, Tipán-Salazar and Yusta (ICREPQ'25), IEA WEO-2023 APS scenario (`DATOS Y RESULTADOS modelo articulo publicado.xlsx`). It is taken as constant 2024 euros.
- **Weather:** PVGIS-SARAH3 typical meteorological year for Madrid (`tmy_40.428_-3.701_2005_2023.csv`). Each TMY month is taken from the 2005-2023 hourly PV series (`PpvuMadridSarah20052023_localtime19years.inc`).
- **Load, tariff periods and access tolls:** 2023 files (`*_y2023.inc`).
- **Historical reference:** 2007-2023 (`*_17years.inc`), from `EnergyStorage_Optimization_multianual`.

## Reproduce
```
pip install numpy pandas scipy numpy-financial openpyxl gurobipy   # or highspy (--solver=highs)
python correr_futuro.py
```
`construir_futuro.py` builds the input set `futuro_tmy`. `correr_futuro.py` runs the 10 cases of the paper: forecast and historical optima with and without degradation, the cross-regret cases (`--fijar`, `--fijar-equipos`) and the sensitivity to a battery CAPEX 20 % higher (150 US$/kWh, tag `cbess150`). Battery CAPEX is 125 US$/kWh (Ember, 2025); battery fade 1.5 %/yr, PV 0.5 %/yr, project life n = 20 years. Cases already solved are skipped.

`analizar_despacho.py` computes the battery charge sources (PV or grid), the mean prices of grid charging and of discharge, and the share of discharge exported, from the hourly solution files (`solution_*.csv.gz`, written when `pvbess_multianual.py` runs without `--sin-horario`; not included because of their size).

## Results
`results_summary_*.csv` contain every case of the paper, with design, contracts, cash flows, NPV, IRR, payback, LCOE, LCOE_s, LCOE_0 and V.

| Case (with degradation) | PV kWp | BESS kWh | NPV M US$ | IRR % |
|---|---|---|---|---|
| Historical prices 2007-2023, battery 125 US$/kWh | 5960 | 10953 | 4.62 | 18.1 (ex post) |
| Forecast prices 2028-2047, battery 125 US$/kWh | 3883 | 11636 | 1.74 | 12.9 |
| Historical prices, battery 150 US$/kWh | 5467 | 8249 | 4.33 | - |
| Forecast prices, battery 150 US$/kWh | 3636 | 10225 | 1.41 | 12.0 |

The forecast plant has a third less PV; a design sized with past prices loses 39 % of its NPV under forecast prices; and with forecast prices the NPV is about three times more sensitive to battery cost (-19 % vs -6 % for +20 % CAPEX).
