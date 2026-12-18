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
`construir_futuro.py` builds the input set `futuro_tmy`. `correr_futuro.py` runs the 8 cases of the paper: forecast and historical optima with and without degradation, and the cross-regret cases (`--fijar`, `--fijar-equipos`). Battery CAPEX is 125 US$/kWh (Ember, 2025); battery fade 1.5 %/yr, PV 0.5 %/yr, project life n = 20 years. Cases already solved are skipped.

## Results
`results_summary_*.csv` contain every case of the paper, with design, contracts, cash flows, NPV, IRR, payback, LCOE, LCOE_s, LCOE_0 and V.
