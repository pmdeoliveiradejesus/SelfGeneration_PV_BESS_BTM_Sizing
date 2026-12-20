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
| `evaluar_diseno.py` | Fixes a design and its contracted capacities, and re-optimizes the dispatch for each historical year and project age (1, 4, ..., 19, 20). With linear degradation it enforces the average cycle limit (N_cyc/20 per year) and writes `eval_<tag>_cy.csv` (`--sin-ciclos` disables it). Passes the export tax and toll parsed from the tag. Can be resumed |
| `correr_ee.py` ... `correr_ee5.py` | Batches of all runs, resumable (below) |
| `bootstrap_contratos.py` | Discounting and levelization of the year-by-age flows |
| `numeros.py` | Computes every number of the paper from `results/` (bootstrap, risk-adjusted floors and ceilings, heterogeneous preferences, block length, α, discount rate, floors without 2021-2022, rolling out-of-sample, TYNDP stress test) and writes `results/numeros.json`. `bootstrap_contratos.py` reads `eval_<tag>_cy.csv` when present (set `EVAL_CY=0` to use the files without the cycle limit) |
| `tablas.py <dir>` | Writes the LaTeX rows of every table of the paper from `numeros.json` |
| `figuras.py` | Draws `figures/*.pdf` from `numeros.json` |

New options of `pvbess_multianual.py`:

| Option | Effect |
|---|---|
| `--riesgo=cvar:<beta>:<lambda>` | Maximizes (1-λ)·E[NPV] + λ·CVaR_β(NPV_y), with each data year as a scenario (owner's view: savings against the grid) |
| `--riesgo=cvar:<beta>:<lambda>:dev` | Developer's view: the grid-only cost of every year is replaced by its mean, so the CVaR acts on the cost of supply |
| `--ciclos-anuales=N` | Caps the equivalent cycles in each year (used by the evaluator) |
| `--tasa-export=t`, `--peaje-gen=x` | Tax on export revenue (e.g. 0.07, IVPEE) and generation toll [EUR/MWh] |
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
| `correr_ee4.py` | Rolling out-of-sample designs (2007-2011/13/17/19), CVaR with λ = 0.99 and β = 0.8/0.9, 7 % export tax, more designs under TYNDP, and all evaluations with the cycle limit |
| `correr_ee5.py` | 2D grid battery cost × spot level, developer CVaR designs (λ = 0.5, 0.99), their TYNDP runs and evaluations |
| `correr_ee6.py` | Every design under TYNDP-27/47 with the PV of 2009 and under OMIE-24 (2024 prices repeated, recent-past hold-out), with the optimum of each; the 2022 optimum under TYNDP-27/47; AE export-tax runs without generation toll |
| `correr_ee7.py` | The 17-year design at a battery cost of 125 USD/kWh (as in Applied Energy): evaluation for the bootstrap and stress test under TYNDP-27/47 |
| `correr_ee8.py` | Every design under SRM-27/47, the regression forecast of the Applied Energy companion (input set `futuro_tmy`), with the optimum; battery 185 USD/kWh |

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
   - Run `correr_ee.py` to `correr_ee8.py` in that order.
   - Run the robustness checks:
     - `--ncyc=8000 --tag=ncyc8000` for the single-year optima;
     - `--mbess=10` for y2021 and y2022;
     - the CVaR and regret designs under TYNDP with `--cronologico --fijar=... --tag=ee185`.

## Notes

- **File names.** Runs at 185 USD/kWh under TYNDP carry `--tag=ee185`, so that the Applied Energy runs at 125 USD/kWh in the same folder are not overwritten.
- **CVaR with λ = 1.** The dispatch of the years outside the tail does not enter the objective and the design is not unique. The paper uses λ = 0.99. The NPVs reported in the paper come from `evaluar_diseno.py`, which re-optimizes the dispatch with the design fixed.
- **Perfect foresight.** Within each year the dispatch knows all hourly prices, so operating values are upper bounds.
- **Validation.** The mean NPV of the bootstrap of the 17-year design with the cycle limit (4.02 million USD) is within 0.6 % of the NPV of the optimization (4.04 million USD).
- **TYNDP.** A single deterministic path, used as a stress test; it is not mixed into the CVaR (with α = 0.95 any path with probability above 5 % would be the whole tail).

## Licence

Same licence as the repository.


## Price series

HIST-07/23: OMIE prices and PV output for Madrid, 2007-2023. TYNDP-27/47: ENTSO-E TYNDP 2024 National Trends (2030 and 2040, interpolated) for a project built in 2027 and operated in 2028-2047 (input set `futuro_tyndp`; `futuro_tyndp_pv09` with the PV output of 2009). OMIE-24: actual 2024 prices repeated over 2028-2047 (input set `futuro_r2024`). SRM-27/47: regression forecast of Naval, Tipán-Salazar and Yusta used in the Applied Energy companion (input set `futuro_tmy`).
