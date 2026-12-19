# Risk-adjusted contract floor prices for behind-the-meter solar and storage

Replication material for the paper *"Risk-adjusted floor prices for contracts with prosumers that size and operate solar and storage optimally"* (in preparation for Energy Economics).

The paper extends the risk-neutral floor price of a behind-the-meter contract (the levelized cost of supply, $LCOE_s$) to risk-averse parties. Prices are valued with a coherent mean-CVaR risk measure, for a full-supply PPA, an on-site PPA and an asset lease. These prices are measured with:

- the multi-year sizing and dispatch model of `../EnergyStorage_Optimization_multianual` (17 years of hourly Spanish prices and PV output for Madrid, 2007-2023);
- a circular block bootstrap of 20-year paths;
- risk-averse designs: CVaR and minimax regret over the historical years;
- an out-of-sample test (design with 2007-2015, evaluate on 2016-2023);
- the ENTSO-E TYNDP 2024 scenario for 2028-2047 as a regime shift (built in `../Future_PV_BESS_Sizing`).

## Assumptions

- **Case:** data center in Madrid, constant 1 MW load, 1 MW connection, Spanish 6.1TD access tariff.
- **Costs:** PV 388 USD/kWp, battery 185 USD/kWh, inverters 48 USD/kW, soft-cost factor 1.2.
- **Finance:** discount rate 7.7 %, escalation 2.5 %, 20 years.
- **Degradation:** PV 0.5 %/yr, battery 1.5 %/yr, 6000 cycles.
- **Excess-power term:** L1 bound.
- **Prices:** constant EUR of 2024, 1.1 USD/EUR.

## Contents

| Folder | Content |
|---|---|
| `scripts/` | Model and analysis scripts (below) |
| `results/` | Every `results_summary_*` and `results_by_year_*` file used in the paper, the year-by-age evaluations `eval_*.csv`, and `numeros.json` with every number reported in the paper |
| `figures/` | Figures 1-5 of the paper |

### Scripts

| Script | Purpose |
|---|---|
| `pvbess_multianual.py` | Sizing and dispatch MILP (Gurobi or HiGHS). New options, described below. Backward compatible with `../EnergyStorage_Optimization_multianual` |
| `construir_factorial.py` | Builds the input sets, including `rango:A-B` (consecutive years, e.g. `y2007_2015`) |
| `evaluar_diseno.py` | Fixes a design and its contracted capacities, and re-optimizes the dispatch for each historical year and project age (1, 4, ..., 19, 20). Writes `eval_<tag>.csv` and can be resumed |
| `correr_ee.py`, `correr_ee2.py`, `correr_ee3.py` | Batches of all runs, resumable (below) |
| `bootstrap_contratos.py` | Discounting and levelization of the year-by-age flows |
| `numeros.py` | Computes every number of the paper from `results/` (bootstrap, risk-adjusted floors and ceilings, out-of-sample, TYNDP) and writes `results/numeros.json` |
| `figuras.py` | Draws `figures/*.pdf` from `numeros.json` |

New options of `pvbess_multianual.py`:

| Option | Effect |
|---|---|
| `--riesgo=cvar:<beta>:<lambda>` | Maximizes (1-λ)·E[NPV] + λ·CVaR_β(NPV_y), with each data year as a scenario |
| `--riesgo=regret` | Minimizes the maximum regret against the single-year optima |
| `--kpot=a` | Scales the capacity tariffs and the excess-power term |
| `--precio-nivel=a`, `--precio-dif=b` | Scales the spot price level, and its deviation from the daily mean |
| `--mbess=k` | Battery inverter bound = k × connection |

The runs launched by each batch:

| Batch | Runs |
|---|---|
| `correr_ee.py` | TYNDP: optimal design, and the 17-year design fixed. Year-by-age evaluation of four designs |
| `correr_ee2.py` | Divergence sweep (battery cost, capacity tariffs, spot level and spread). CVaR and minimax-regret designs, and their evaluation |
| `correr_ee3.py` | Out-of-sample test: designs with 2007-2015 and 2016-2023, their evaluation, and the 2015 design under TYNDP |

## Reproduction

1. **Without the optimizer.** All results are included. From this folder:
   ```
   python scripts/numeros.py
   python scripts/figuras.py
   ```
   The first command regenerates `results/numeros.json`, and the second regenerates the figures. The bootstrap uses fixed seeds.

2. **With the optimizer (Gurobi).**
   - Copy `scripts/*.py` into `../EnergyStorage_Optimization_multianual`, which holds the 17-year input files.
   - Copy the `futuro_tyndp` input files from `../Future_PV_BESS_Sizing` (built with `construir_futuro.py --tyndp=...`).
   - Build the single-year sets: `python construir_factorial.py anos`.
   - Run the single-year optima:
     ```
     for y in 2007..2023: python pvbess_multianual.py y<y> --excesos=l1 --deg=lin --sin-horario
     ```
   - Run `correr_ee.py`, `correr_ee2.py` and `correr_ee3.py` in that order.
   - Run the robustness checks:
     - `--ncyc=8000 --tag=ncyc8000` for the single-year optima;
     - `--mbess=10` for y2021 and y2022;
     - the CVaR and regret designs under TYNDP with `--cronologico --fijar=... --tag=ee185`.

## Notes

- **File names.** Runs at 185 USD/kWh under TYNDP carry `--tag=ee185`, so that the Applied Energy runs at 125 USD/kWh in the same folder are not overwritten.
- **CVaR with λ = 1.** The dispatch of the years outside the tail does not enter the objective, so the NPV reported by the optimization is a lower bound. The design is valid. The NPVs reported in the paper come from `evaluar_diseno.py`, which re-optimizes the dispatch with the design fixed.
- **Perfect foresight.** Within each year the dispatch knows all hourly prices, so operating values are upper bounds.
- **Validation.** The mean NPV of the bootstrap of the 17-year design (4.03 million USD) reproduces the NPV of the optimization (4.04 million USD).

## Licence

Same licence as the repository.
