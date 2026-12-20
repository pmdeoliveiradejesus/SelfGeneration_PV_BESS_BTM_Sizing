# Future_PV_BESS_Sizing

Code and data for:

P. M. De Oliveira-De Jesus, J. M. Yusta, *Sizing behind-the-meter solar and storage for a duck-curve future: a multi-year optimization with forecast Spanish electricity prices for 2027-2047* (in preparation for Applied Energy).

A 1 MW data center in Madrid sizes a PV array, a battery and the contracted power of each period of the Spanish tariff 6.1TD. The model is the multi-year MILP of the folder `EnergyStorage_Optimization_multianual` with a chronological mode (`--cronologico`):
- project year k = 1..20 uses the forecast prices of year 2027 + k (investment in 2027, operation 2028-2047);
- each year is weighted by its present-value factor (1+e)^(k-1)/(1+i)^k;
- PV and battery capacities degrade exactly year by year.

## Data
- **Reference price forecast:** hourly day-ahead forecast of Naval, Tipán-Salazar and Yusta (ICREPQ'25), IEA WEO-2023 APS scenario (`DATOS Y RESULTADOS modelo articulo publicado.xlsx`), taken as constant 2024 euros.
- **Second scenario, TYNDP 2024:** hourly marginal cost of the Spanish bidding zone ES00, National Trends 2030 and 2040, climate year 2009, from the ENTSO-E/ENTSOG TYNDP 2024 market-model standard output files (`MMStandardOutputFile_NT{2030,2040}_Plexos_CY2009_2.5_v40.xlsx`, https://2024.entsos-tyndp-scenarios.eu/download/). Extracted series: `tyndp2024_NT2030_ES00_CY2009.csv`, `tyndp2024_NT2040_ES00_CY2009.csv` (364 days, last day repeated). Path 2028-2029 = 2030, linear interpolation hour by hour 2030-2040, 2041-2047 = 2040.
- **Recent past:** actual 2024 OMIE day-ahead prices for Spain, local time (`omie_2024_spain_localtime.csv`), repeated over the horizon.
- **Weather:** PVGIS-SARAH3 typical meteorological year for Madrid (`tmy_40.428_-3.701_2005_2023.csv`); each TMY month is taken from the 2005-2023 hourly PV series (`PpvuMadridSarah20052023_localtime19years.inc`). Option `--pv09` uses the 2009 weather year (climate year of TYNDP).
- **Load, tariff periods and access tolls:** 2023 files (`*_y2023.inc`).
- **Historical reference:** 2007-2023 (`*_17years.inc`), from `EnergyStorage_Optimization_multianual`.

## Reproduce
```
pip install numpy pandas scipy numpy-financial openpyxl gurobipy   # or highspy (--solver=highs)
python correr_futuro.py      # reference forecast vs historical: optima, cross-regret, battery 150 US$/kWh (10 cases)
python correr_revision.py    # evening-bias corrections, 2024 benchmark, ablation, battery-cost sweep (16 cases)
python correr_tyndp.py       # TYNDP scenario: optimum, cross-regret, ablation, battery-cost sweep (11 cases)
python correr_ronda2.py      # TYNDP checks (scarcity cap, PV 2009, steps), missing regret cells, export tax,
                             # evening-corrected forecast in the ablation and regret matrix (15 cases)
python correr_ronda3.py      # evening-corrected design in historical and 2024 prices; discount rate 6 % and 9 % (6 cases)
python estado.py             # progress of a running batch (in another console)
```
Each script builds its input sets with `construir_futuro.py` (options `--tmy`, `--pico`, `--perfil`, `--precios`, `--tyndp`, `--escalon`, `--tope`, `--pv09`) and skips cases already solved. Main options of `pvbess_multianual.py` added for this paper: `--cronologico`, `--cbess=`, `--fijar=` / `--fijar-equipos=` (evaluate a fixed design), `--sin-pv` / `--sin-bess` (ablation), `--tasa-export=` / `--peaje-gen=` (export tax and generation toll), `--tag=` (always use it when a parameter is not in the file name). Battery CAPEX 125 US$/kWh (Ember, 2025); battery fade 1.5 %/yr, PV 0.5 %/yr; n = 20 years; all cases solved to optimality with Gurobi 13 (4-10 min each, up to 35 min for a few degenerate cases).

`analizar_despacho.py` computes the battery charge sources (PV or grid), the mean prices of grid charging and of discharge, and the share of discharge exported, from the hourly solution files (`solution_*.csv.gz`, written when `pvbess_multianual.py` runs without `--sin-horario`; not included because of their size).

## Results
`results_summary_*.csv` contain every case of the paper (design, contracts, cash flows, NPV, IRR, payback, LCOE, LCOE_s, LCOE_0, V). All with degradation and battery 125 US$/kWh unless stated.

| Design (rows) / price scenario (columns), NPV M US$ | Historical | Actual 2024 | Reference | Reference, evening corrected | TYNDP |
|---|---|---|---|---|---|
| Historical design (PV 5960 kWp, BESS 10953 kWh) | **4.62** | 2.81 | 1.10 | 0.42 | -0.61 |
| 2024 design (5864 / 11940) | 4.59 | **2.84** | 1.23 | 0.51 | -0.58 |
| Reference design (3883 / 11636) | 3.04 | 2.18 | **1.74** | 1.06 | -0.10 |
| Evening-corrected design (3554 / 9887) | 2.98 | 2.14 | 1.71 | **1.08** | 0.01 |
| TYNDP design (2298 / 2984) | 2.67 | 1.74 | 0.86 | 0.65 | **0.30** |

Designs sized with the past (17 years or 2024) are nearly identical and lose money if the evening spread narrows (TYNDP); the evening-corrected design keeps a positive NPV in the three futures and has the smallest maximum regret over them. Without the battery the project loses 92 % of its value with the reference forecast, 87 % with the corrected one, 28 % with TYNDP and 20 % with historical prices.

## Data licences
The TYNDP series are extracted from files that ENTSO-E/ENTSOG make available for free download; the OMIE prices are public market data. Please cite the original sources. The reference forecast file is shared with the permission of its authors.

## Change of 20 December 2026

The export-tax sensitivity (runs R7 and R8 of `correr_ronda2.py`) now applies the 7 % tax on the value of electricity production with no generation toll, since Spanish generators pay no access toll. The previous runs used a toll of 0.5 EUR/MWh; the results are the same to the precision reported (reference forecast NPV 1.62 M US$, TYNDP 0.30 M US$). Price series are now labelled SRM-27/47 (regression forecast), SRM-27/47c (evening-corrected), TYNDP-27/47, OMIE-24 (2024 prices repeated) and HIST-07/23 (historical benchmark).
