# Replication package — Utilities Policy paper and companion paper on subsidies

This folder of the repository [SelfGeneration_PV_BESS_BTM_Sizing](https://github.com/pmdeoliveiradejesus/SelfGeneration_PV_BESS_BTM_Sizing) contains the data and code of the paper below. The parent repository holds the sizing models of De Oliveira-De Jesus et al. (2026), including the MILP version solved with HiGHS; `model/sizing_model.py` here is that MILP version with all the cases analyzed in the paper selectable from the command line.

**Paper:** P. M. De Oliveira-De Jesus, *The cost of supplying a prosumer: levelized costs of electricity and contract price floors for optimally sized and operated behind-the-meter solar and storage*, submitted to *Utilities Policy*.

**Companion paper:** P. M. De Oliveira-De Jesus, *Subsidizing prosumers that choose their own size* (working paper), which uses the subsidy and carbon runs of this folder.

**Contact:** Paulo M. De Oliveira-De Jesus, School of Engineering, Universidad de los Andes, Bogotá, Colombia.

## One command

```bash
pip install numpy pandas matplotlib
python reproduce.py
```

This takes a few seconds and needs no optimizer or solver licence. It:

- reads the model inputs in `data/inputs/` and the optimization results in `data/model_outputs/`;
- applies the closed-form accounting of Section 3 of the paper (Eqs. 1–11, Tables 2 and 9);
- writes Tables 5, 6 and 8 of the Utilities Policy paper, and the subsidy and carbon tables of the companion paper, to `tables/` (CSV and LaTeX);
- writes Figure 2 of the paper (`fig_decomposition3.pdf`) and the figures of the companion paper to `figures/` (PDF); Figures 3 and 4 of the paper are drawn by `make_fig_floor.py` and `make_fig_contracts.py`, and Figure 1, a schematic of the three arrangements, by `figures/fig_arrangements.tex` (TikZ; `pdflatex fig_arrangements.tex`);
- writes `key_numbers.txt`, which compares 252 reported numbers with the recomputed values: those of the Utilities Policy paper (tables, figures, and text) and, marked `[companion]`, those used only by the companion paper.

The script exits with code 0 only if all of them match to the precision reported.

## What reproduces what

Table and figure numbers refer to the Utilities Policy version of the paper. Some output file names follow an earlier numbering (e.g. `table6_bounds` holds Table 8); the table below gives the correspondence.

| Paper item | Output | Source data |
|---|---|---|
| Table 4 (assumptions), $CRF$, $CRF_e$, $E_{b0}$, $CP_0$ | header of `key_numbers.txt` | parameters in `reproduce.py`, section 1; `data/inputs/` |
| Table 5 (designs, levelized costs, Proposition 1) | `tables/table5_designs.*` (the Ember column is for the companion paper) | `results_summary_optimal.csv`, `_nocontract.csv` |
| Table 6 (value of optimal sizing and dispatch), rule-dispatch rows | `tables/tab_optvalue_rule.*` | `results_rule_optimal.csv`, `results_rule_best.csv` (from `model/rule_dispatch.py`) |
| Table 7 (levelized costs reported) | `key_numbers.txt` | as Tables 5 and 6 |
| Zero and negative prices (532 h, 247 h, 757 MWh, 623 MWh, 77 MWh) | `key_numbers.txt` | `data/inputs/lambda_spain_localtime.inc`, `hourly/solution_optimal.csv` |
| Table 8 (contract price bounds, Proposition 2) | `tables/table6_bounds.*` (Ember rows: companion paper) | as Table 5 |
| Figure 1 (the three contract arrangements, schematic) | `figures/fig_arrangements.pdf` (`fig_arrangements.tex`) | Table 2 |
| Figure 2 (decomposition of $LCOE_s$: two NPV-maximizing designs and the best design under the rule) | `figures/fig_decomposition3.pdf` | as Tables 5 and 6 |
| Figure 3 (floor price of a full-supply PPA) | `figures/fig_floor.pdf` (`make_fig_floor.py`) | Tables 5 and 6 |
| Figure 4 (bargaining ranges of the on-site PPA and the lease) | `figures/fig_contracts.pdf` (`make_fig_contracts.py`) | Tables 5 and 6 |
| Figures quoted in the text (asset LCOE per MWh produced 72.1 and per MWh used 79.3; extra purchases 1.6; network and regulated payments 364 → 62 kUSD/yr, −83 %; battery replacement ~7 and wear ~12 USD/MWh) | `key_numbers.txt`, section 8c of `reproduce.py` | `results_summary_optimal.csv`, `results_rule_*.csv`, `hourly/solution_optimal.csv`, `data/inputs/psi.inc` |
| Self-build outside option (Eq. 7: 131.5, 102.6, 10.2 and 11.8 USD/MWh at a 10 % discount rate), Proposition 3 (gross and net exposures: $X_b$ = 23.4, $X_0$ = 83.7, $N$ = 6.4, ranges 37.2–49.6 USD/MWh), wear cost in the three designs of Table 6 (12.2, 10.6, 7.8; floors with wear 111.1 and 109.9; gap 5.3), generation tax on exports (1.2), Table 9 (first-order tariff effects 0.87, 0.14, −0.28; payments reduced by ~300 kUSD/yr per MW), first-year equivalents (111.0, 76.8), on-site PPA per MWh delivered (83.8, 140.8) | `key_numbers.txt`, section 8d of `reproduce.py` | `results_summary_optimal.csv`, `hourly/solution_optimal.csv`, `data/inputs/` |
| Companion paper: 30 % investment subsidy | `tables/table7_subsidy.*` | `results_summary_optimal.csv`, `_sub30.csv` |
| Companion paper: subsidy sweep, 0–50 % | `figures/fig_sweep.pdf`, `tables/figure2_subsidy_sweep.*` | `results_summary_sub05.csv` … `_sub50.csv` |
| Companion paper: carbon thresholds (16.0 USD/MWh, 156 and 43 USD/t) | `tables/table8_carbon.*`, `figures/fig_carbon.pdf` | as above, plus emission factors in `reproduce.py`, section 1 |
| Companion paper: decomposition with the Ember configuration and the subsidized design; Ember figures (92.5 % served, 112.2 USD/MWh served) | `figures/fig_decomposition.pdf`, `key_numbers.txt` | as above, `results_summary_ember*.csv` |

## Data

### `data/inputs/` — hourly inputs of the sizing model (8 760 h, local time: the 365 days of 2024 other than 29 February)

| File | Content | Source |
|---|---|---|
| `lambda_spain_localtime.inc` | Day-ahead spot price, Spain, 2024 [EUR/kWh] | OMIE, https://www.omie.es/ |
| `psi.inc` | Network access charges and regulated charges paid on withdrawals [EUR/kWh] | Spanish 6.1TD tariff, as in De Oliveira-De Jesus et al. (2026) |
| `periodo.inc` | Capacity tariff block (P1–P6) of each hour | Spanish 6.1TD calendar |
| `PpvuMadridSarah20052023_localtime.inc` | PV output per unit of capacity, representative year for Madrid built from satellite irradiance for 2005–2023 | PVGIS-SARAH, as in De Oliveira-De Jesus et al. (2026) |
| `PluDataCenter.inc` | Load factor of the data center (constant, equal to 1) | — |

### `data/model_outputs/` — results of each optimization run

- **`results_summary_<case>.csv`:** one file per run, holding the annual quantities in the columns *Variable, Value, Unit*. Examples are installed capacities, CAPEX, O&M, purchases $E_b$, capacity charges $CP$, sales $E_s$, the grid-only payments $E_{b0}$ and $CP_0$, NPV, IRR, and LCOEs.
- **The cases are:**
  - `optimal`: the NPV-maximizing design, energy and capacity optimized;
  - `nocontract`: the NPV-maximizing design with energy only optimized, contracted capacity fixed at 1 MW in the six blocks;
  - `ember`, `ember_island`: the Ember configuration, with grid connection and as an island (companion paper only);
  - `subXX`: re-optimization with an investment subsidy of XX %.
- **`hourly/solution_optimal.csv`:** the hourly dispatch of the NPV-maximizing design, in kW. Its columns are:
  - `Pb`: purchases;
  - `Ppv`: PV used;
  - `Pd`: battery discharge;
  - `Ppvmax`: PV available;
  - `Ps`: sales;
  - `Pc`: battery charge;
  - `SOC`: state of charge in kWh;
  - `SpotPrice`: spot price in EUR/kWh.

All files are plain text and machine-readable.

## Regenerating the model outputs (optional)

`model/sizing_model.py` is the sizing and dispatch model of Appendix A: a Big-M MILP with 8 760 hourly periods. It writes the files in `data/model_outputs/`. Run it from the `model/` folder:

```bash
pip install gurobipy highspy numpy numpy-financial
cd model
python sizing_model.py --case optimal
python sizing_model.py --case nocontract
python sizing_model.py --case ember
python sizing_model.py --case ember_island
for s in 0.05 0.10 0.15 0.20 0.25 0.30 0.35 0.40 0.45 0.50; do python sizing_model.py --case subsidy --sub $s; done
```

**Solvers.**
- `gurobipy` is used only to build the model and write it in MPS format. The free, size-limited `gurobipy` licence is enough for that step.
- The model is then solved with the open-source solver **HiGHS** (`highspy` 1.16.0, MIT licence). HiGHS solves an LP relaxation first, then the MILP from a start built from the relaxation.

**Solving the MPS file directly.** `sizing_model.py` builds a warm start from the LP relaxation before calling HiGHS. Solving `bigm_model.mps` cold with HiGHS reaches the reported NPV only as a bound within a few minutes and may not prove optimality; use `sizing_model.py` to reproduce the runs.

**Run times and gaps.**
- Each run takes 1–2 minutes on a laptop.
- The runs at 40, 45, and 50 % subsidy stopped at the 900 s time limit, with relative MIP gaps of 0.47 %, 0.40 %, and 0.28 %.
- All other runs are proven optimal.

**Battery state of charge.** As in the published model, the initial state of charge is free and the cyclic condition is not imposed (the constraint is commented out in `sizing_model.py`); imposing it lowers the Madrid NPV by 0.2 %.

**Non-unique dispatch.** The 2024 Spanish spot price is exactly zero in 532 hours. In those hours, selling or curtailing PV gives the same NPV. Other solvers may therefore return a different split between `Ws` and curtailment, with the same NPV and the same $LCOE_s$.

## Computational cost of the subsidy sweep

`docs/computational_report_subsidy_sweep.pdf` documents the model size, the computing environment, the solve time and MIP gap of each run of the subsidy sweep of the companion paper, and the costs of reproduction. The solver logs of every run are in `data/model_outputs/solver_logs/`.

## Software used

The package was run with:
- Python 3.13;
- numpy 2.5.3, pandas 3.0.5, and matplotlib 3.11.2;
- for the model only: highspy 1.16.0 and gurobipy 14.0.

## Licence

Code: MIT. Data: CC BY 4.0. The original sources of the input data (OMIE, PVGIS) retain their own terms.

## References

De Oliveira-De Jesus, P.M., Salas D., A.J., Yusta, J.M., 2026. Model for optimal sizing of photovoltaic and battery energy storage systems considering an efficient scheme for contracted power capacity. J. Energy Storage 180, 124014.

### Self-consumption rule (Table 6)

`model/rule_dispatch.py` simulates the same system with a price-blind self-consumption rule (PV to load, surplus to battery, then export up to 1 MW, then curtailment; deficits from battery, then grid; no grid charging, no battery exports) and evaluates it with the same cost formulas and parameters as the MILP. It needs no solver.

```
cd model
python rule_dispatch.py          # NPV-maximizing design under the rule -> results_rule_optimal.csv
python rule_dispatch.py --grid   # grid search of the best design under the rule (about 1 min) -> results_rule_grid.csv, results_rule_best.csv
```

Note: the best design under the rule lies at the longest duration of the grid (6 h); evaluating durations of 8 and 10 h (PV 4.5–6.5 MWp, battery 4–12 MWh) with `rule_dispatch.evaluate` gives lower NPVs.

### Figure 3 (floor price of a full-supply PPA)

`python make_fig_floor.py` draws `figures/fig_floor.pdf` from the values of Tables 5 and 6.

### Figure 4 (bargaining ranges of the on-site PPA and the lease)

`python make_fig_contracts.py` draws `figures/fig_contracts.pdf` from the levelized components of Tables 5 and 6.
