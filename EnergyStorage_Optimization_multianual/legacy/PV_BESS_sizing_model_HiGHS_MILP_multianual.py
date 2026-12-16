#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Optimal sizing of PV + BESS behind the meter -- multi-year chronological version (MILP, HiGHS).

Same model as PV_BESS_sizing_model_BigM_HiGHS_MILP.py (J. Energy Storage 180 (2026) 124014),
run over Y consecutive years of hourly data (Y*8760 hours) instead of one representative year:
  - one design (PV, battery, inverter) and one set of contracted capacities P1..P6 for all years;
  - hourly dispatch for every hour of every year, with the state of charge carried over;
  - the annual cash flow is the AVERAGE over the Y years of energy purchases and sales;
    capacity charges and O&M are annual; the NPV and levelized costs use that average year.
With Y = 1 and the published input files it reproduces the published results.

The model is built directly as a sparse matrix and passed to HiGHS (highspy). gurobipy is not
needed, so there is no size limit and no licence. Requirements:
    pip install highspy numpy scipy numpy-financial

Solution strategy (MODO = 'MILP'):
  (1) LP relaxation (binaries w1, w3 relaxed to [0, 1]); it is an upper bound of the MILP.
  (2) If the LP solution never charges and discharges, nor buys and sells, in the same hour,
      it is feasible for the MILP and therefore optimal: the binaries are set from it.
  (3) Otherwise the binaries are set from the LP flows, passed as a MIP start, and the HiGHS
      MIP solver closes the gap.
MODO = 'LP' stops after step (1).

Input sets (CONJUNTO): '5years' (2018-2022), '6years' (2018-2023), '10years' (2014-2023), '16years' (2008-2023), '19years' (2005-2023), 'publicado' (published
2024 files, 8760 h), or the same names ending in '_publicada' (4 holidays of the published
calendar). Build the inputs with construir_entradas_multianual.py.
"""
import sys, re, csv, time
import numpy as np
import scipy.sparse as sp
import highspy
import numpy_financial as npf

# Optional flags (anywhere on the command line):
#   --fijar=<results_summary_*.csv>          fix PV, battery, inverter AND contracted P1-P5 of a previous run;
#                                            only the dispatch is optimized (may be infeasible if P1-P5 are too low)
#   --fijar-equipos=<results_summary_*.csv>  fix PV, battery and inverter only; P1-P5 and dispatch are optimized
FIJAR = next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith('--fijar=') or a.startswith('--fijar-equipos=')), None)
SOLO_EQUIPOS = any(a.startswith('--fijar-equipos=') for a in sys.argv[1:])
sys.argv = [a for a in sys.argv if not a.startswith('--fijar')]
# Optional flag --deg=<scenario>: simple linear degradation (see DEGRADATION below).
#   none (default, published model) | base (PV 0.5 %/yr, BESS 2 %/yr, cycle-life cap, no replacement)
#   | repl (as base, battery replaced at mid-life, year n/2)
DEG = next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith('--deg=')), 'none')
#   --repl-cost=<x>: cost of the replacement battery relative to today's CAPEX (default 1.0; e.g. 0.6 if prices fall)
REPL_ARG = next((float(a.split('=', 1)[1]) for a in sys.argv[1:] if a.startswith('--repl-cost=')), None)
#   --sin-contratacion: contracted capacity P1-P5 fixed at the feeder limit (no optimized contracting)
SIN_CONTR = '--sin-contratacion' in sys.argv
sys.argv = [a for a in sys.argv if not a.startswith('--deg=') and not a.startswith('--repl-cost=') and a != '--sin-contratacion']
CONJUNTO = sys.argv[1] if len(sys.argv) > 1 else '5years'
MODO = sys.argv[2] if len(sys.argv) > 2 else 'MILP'          # 'MILP' or 'LP'
# Third argument: 'ciclico' (default) imposes final SOC >= initial SOC; 'noCiclico' reproduces the published model
CICLICO = (sys.argv[3].lower() != 'nociclico') if len(sys.argv) > 3 else True
GUARDAR_HORARIO = True   # write the hourly solution (about 25 MB for 19 years)
TIME_LIMIT = 6 * 3600    # s, MIP phase
GAP = 1e-4
THREADS = 0              # 0 = HiGHS default
# Fourth argument: LP algorithm for the relaxation: 'ipm' (default, interior point + crossover),
# 'simplex' (dual simplex, returns a vertex) or 'ipm_nox' (interior point without crossover).
LP_ALG = sys.argv[4].lower() if len(sys.argv) > 4 else 'ipm'

if CONJUNTO == 'publicado':
    paths = {'lambda': 'lambda_spain_localtime.inc', 'psi': 'psi.inc', 'Plu': 'PluDataCenter.inc',
             'Ppvu': 'PpvuMadridSarah20052023_localtime.inc', 'periodo': 'periodo.inc'}
else:
    paths = {'lambda': f'lambda_spain_localtime_{CONJUNTO}.inc', 'psi': f'psi_{CONJUNTO}.inc',
             'Plu': f'PluDataCenter_{CONJUNTO}.inc',
             'Ppvu': f'PpvuMadridSarah20052023_localtime{CONJUNTO}.inc', 'periodo': f'periodo_{CONJUNTO}.inc'}
FIRST_YEAR = {'5years': 2018, '6years': 2018, '10years': 2014, '16years': 2008, '17years': 2007, '19years': 2005, 'publicado': 2024}.get(CONJUNTO.replace('_publicada', ''), 1)


def read_inc(path):
    txt = open(path, encoding='utf-8').read().replace('\r', '\n')
    pairs = re.findall(r'^\s*t(\d+)\s+([-0-9.Ee+]+)', txt, re.M)
    v = np.zeros(max(int(k) for k, _ in pairs))
    for k, x in pairs:
        v[int(k) - 1] = float(x)
    return v


S = {k: read_inc(p) for k, p in paths.items()}
N = len(S['periodo'])
assert all(len(v) == N for v in S.values()), {k: len(v) for k, v in S.items()}
assert N % 8760 == 0, N
Y = N // 8760
lam, psi, plu, ppvu = S['lambda'], S['psi'], S['Plu'], S['Ppvu']
per = S['periodo'].astype(int)

# ── Parameters (identical to the published model) ──────────────────────────────
Plinst = 1000.0; PmaxF = Plinst
Rmax = 1000; Area = 2.4; eta = 0.2094
eff_c = 0.9624; eff_d = 0.9624; DoD = 0.90
er = 1.1; BoP = 0; Sc = 1.2
OaMpv = 12.5; OaMbess = 5.9
CAPEX_pv = 388; CAPEX_BESS = 185; CAPEX_inverter = 48
i = 7.7 / 100; n = 20; e = 2.5 / 100
ir = (i - e) / (1 + e)
crf = (i * (i + 1) ** n) / ((i + 1) ** n - 1)
crfe = (1 + e) * (ir * (ir + 1) ** n) / ((ir + 1) ** n - 1)
M_bess = 5 * Plinst
kappa = np.array([0, 28.79187, 15.07764, 6.55917, 5.17209, 1.93281, 0.91609]) * er
Cresp_year = 0.0
socmax, socmin = (1 - DoD) / 2 + DoD, (1 - DoD) / 2

# ── DEGRADATION (linear, keeps the model a MILP) ────────────────────────────────
# The cash flows are those of an average year levelized over n years, so time-varying capacity
# is represented by its discounted-equivalent factor f = sum_k cap_k q^k / sum_k q^k, q = (1+e)/(1+i):
#   PV:   cap_k = 1 - D_PV (k-1)                        -> available PV = f_pv * Ppvinst * ppvu
#   BESS: cap_k = 1 - D_BESS * (age_k)                   -> usable window = f_bess * DoD * C
#         (calendar + cycle fade; age restarts at the replacement year in 'repl')
#   Cycle life: lifetime discharge (battery side) <= N_CYC * DoD * C * (number of batteries)
#   Replacement ('repl'): a new battery at year R = n/2, cost REPL_COST * Sc * CAPEX_BESS * C,
#         discounted to year 0 (no residual value at year n, since its life ends then).
D_PV, D_BESS, N_CYC, REPL_COST = 0.005, 0.02, 6000, 1.0
if REPL_ARG is not None:
    REPL_COST = REPL_ARG
assert DEG in ('none', 'base', 'repl'), DEG
R_REPL = n // 2 if DEG == 'repl' else None
_q = (1 + e) / (1 + i)
_w = np.array([_q ** k for k in range(1, n + 1)])
if DEG == 'none':
    f_pv = f_bess = 1.0
else:
    f_pv = float(np.sum((1 - D_PV * np.arange(n)) * _w) / _w.sum())
    _age = np.arange(n) % R_REPL if R_REPL else np.arange(n)
    f_bess = float(np.sum((1 - D_BESS * _age) * _w) / _w.sum())
n_batt = 2 if DEG == 'repl' else 1
c_repl = REPL_COST * Sc * CAPEX_BESS / (1 + i) ** R_REPL if R_REPL else 0.0   # USD per kWh of C, at year 0
socmax_eff = socmin + f_bess * DoD
print(f"Degradation '{DEG}': f_pv {f_pv:.4f}, f_bess {f_bess:.4f}, batteries {n_batt}, "
      f"replacement {c_repl:.1f} USD/kWh (PV at year 0)" if DEG != 'none' else "Degradation: none (published model)")

# ── Variable layout ────────────────────────────────────────────────────────────
blocks = ['SOC', 'Ppv', 'Pd', 'Pc', 'Pb', 'Ps', 'w1', 'w3']
B = {b: k * N for k, b in enumerate(blocks)}
sc = 8 * N
iPpv, iC, iPinv, iSOC0 = sc, sc + 1, sc + 2, sc + 3
iPbmax = {p: sc + 3 + p for p in range(1, 7)}
ncol = sc + 10
t = np.arange(N)
col = lambda b: B[b] + t

cost = np.zeros(ncol)
cost[col('Ps')] = er * lam / (Y * crfe)
cost[col('Pb')] = -er * (lam + psi) / (Y * crfe)
for p in range(1, 7):
    cost[iPbmax[p]] = -kappa[p] / crfe
cost[iPpv] = -OaMpv / crfe - Sc * CAPEX_pv
cost[iC] = -OaMbess / crfe - Sc * CAPEX_BESS - c_repl
cost[iPinv] = -2 * Sc * CAPEX_inverter                       # BESS inverter + PV inverter (= Plinst + PmaxF + Pinv)
load = Plinst * plu
Eb0 = er * np.sum((lam + psi) * load) / Y
CP0 = kappa[1:].sum() * PmaxF
offset = (Eb0 + CP0 - Cresp_year) / crfe - Sc * CAPEX_inverter * (Plinst + PmaxF) - BoP

lb = np.zeros(ncol); ub = np.full(ncol, np.inf)
ub[col('w1')] = 1; ub[col('w3')] = 1
lb[iPbmax[6]] = ub[iPbmax[6]] = PmaxF
if SIN_CONTR:
    for p in range(1, 6):
        lb[iPbmax[p]] = ub[iPbmax[p]] = PmaxF
if FIJAR:
    _d = {r['Variable']: r['Value'] for r in csv.DictReader(open(FIJAR))}
    FIJO_DE = _d.get('Conjunto', 'x')
    for _j, _k in [(iPpv, 'PV capacity'), (iC, 'BESS capacity C'), (iPinv, 'BESS inverter')] + \
                  ([] if SOLO_EQUIPOS else [(iPbmax[p], f'Contracted capacity P{p}') for p in range(1, 6)]):
        lb[_j] = ub[_j] = float(_d[_k])
    print(('Equipment only (P1-P5 free) ' if SOLO_EQUIPOS else '') + f'Design fixed from {FIJAR}: PV {float(_d["PV capacity"]):,.1f} kWp, BESS {float(_d["BESS capacity C"]):,.1f} kWh, '
          f'inverter {float(_d["BESS inverter"]):,.1f} kW, P1-P5 ' + ', '.join(f'{float(_d[f"Contracted capacity P{p}"]):.0f}' for p in range(1, 6)))

rows, cols, vals, rlo, rup = [], [], [], [], []
r0 = [0]


def add(block_terms, lo, up, n_rows=N):
    """block_terms: list of (column index array, coefficient array or scalar)."""
    rr = r0[0] + np.arange(n_rows)
    for c, v in block_terms:
        rows.append(rr); cols.append(np.broadcast_to(c, (n_rows,)).copy())
        vals.append(np.broadcast_to(np.asarray(v, float), (n_rows,)).copy())
    rlo.append(np.broadcast_to(np.asarray(lo, float), (n_rows,)).copy())
    rup.append(np.broadcast_to(np.asarray(up, float), (n_rows,)).copy())
    r0[0] += n_rows


inf = np.inf
add([(col('Pd'), 1), (col('Pb'), 1), (col('Ppv'), 1), (col('Pc'), -1), (col('Ps'), -1)], load, load)  # balance
add([(col('Ppv'), 1), (iPpv, -f_pv * ppvu)], -inf, 0)                                                     # PV availability
prev = np.where(t == 0, iSOC0, B['SOC'] + t - 1)
add([(col('SOC'), 1), (prev, -1), (col('Pc'), -eff_c), (col('Pd'), 1 / eff_d)], 0, 0)             # SOC dynamics
add([(col('Pc'), 1), (iPinv, -1)], -inf, 0)
add([(col('Pd'), 1), (iPinv, -1)], -inf, 0)
add([(col('Pc'), 1), (col('w1'), -M_bess)], -inf, 0)
add([(col('Pd'), 1), (col('w1'), M_bess)], -inf, M_bess)
add([(col('Pb'), 1), (col('w3'), -PmaxF)], -inf, 0)
add([(col('Ps'), 1), (col('w3'), PmaxF)], -inf, PmaxF)
add([(col('SOC'), 1), (iC, -socmax_eff)], -inf, 0)
add([(col('SOC'), 1), (iC, -socmin)], 0, inf)
add([(col('Pb'), 1), (np.array([iPbmax[p] for p in per]), -1)], -inf, 0)                       # contracted capacity
for p in range(1, 6):
    add([(iPbmax[p + 1], 1), (iPbmax[p], -1)], 0, inf, 1)
add([(iPinv, 1), (iC, -2.0)], -inf, 0, 1)
if DEG != 'none':   # lifetime battery-side discharge <= N_CYC * DoD * C * batteries
    rows.append(np.full(N + 1, r0[0])); cols.append(np.append(col('Pd'), iC))
    vals.append(np.append(np.full(N, n / (Y * eff_d)), -N_CYC * DoD * n_batt))
    rlo.append(np.array([-inf])); rup.append(np.array([0.0])); r0[0] += 1
add([(iPinv, 1), (iC, -0.1)], 0, inf, 1)
add([(iSOC0, 1), (iC, -socmax_eff)], -inf, 0, 1)
add([(iSOC0, 1), (iC, -socmin)], 0, inf, 1)
if CICLICO:
    add([(B['SOC'] + N - 1, 1), (iSOC0, -1)], 0, inf, 1)

nrow = r0[0]
A = sp.csc_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(nrow, ncol))
A.sum_duplicates()
print(f"Conjunto {CONJUNTO}: {Y} year(s), {N} hours; {ncol:,} columns, {nrow:,} rows, {A.nnz:,} nonzeros")


def make_highs(integer):
    lp = highspy.HighsLp()
    lp.num_col_, lp.num_row_ = ncol, nrow
    lp.col_cost_, lp.col_lower_, lp.col_upper_ = cost, lb, ub
    lp.row_lower_, lp.row_upper_ = np.concatenate(rlo), np.concatenate(rup)
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_, lp.a_matrix_.index_, lp.a_matrix_.value_ = A.indptr, A.indices, A.data
    lp.sense_ = highspy.ObjSense.kMaximize
    lp.offset_ = offset
    if integer:
        integ = [highspy.HighsVarType.kContinuous] * ncol
        for b in ('w1', 'w3'):
            for j in range(B[b], B[b] + N):
                integ[j] = highspy.HighsVarType.kInteger
        lp.integrality_ = integ
    h = highspy.Highs()
    h.setOptionValue('output_flag', True)
    h.setOptionValue('log_to_console', True)
    if THREADS:
        h.setOptionValue('threads', THREADS)
    h.passModel(lp)
    return h


t0 = time.time()
h = make_highs(False)
h.setOptionValue('solver', 'simplex' if LP_ALG == 'simplex' else 'ipm')
if LP_ALG == 'simplex':
    h.setOptionValue('simplex_strategy', 1)          # dual simplex
else:
    h.setOptionValue('run_crossover', 'off' if LP_ALG == 'ipm_nox' else 'on')
print(f'LP relaxation with {LP_ALG}', flush=True)
h.run()
x = np.array(h.getSolution().col_value)
lp_obj = h.getInfo().objective_function_value
print(f"LP relaxation: {h.modelStatusToString(h.getModelStatus())}, NPV bound {lp_obj:,.2f} USD, {time.time() - t0:,.1f} s")
if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
    sys.exit('The LP relaxation is not optimal (' + h.modelStatusToString(h.getModelStatus()) + '): the MILP has no solution. '
             + ('With --fijar the fixed contracted capacities P1-P5 cannot cover the load in some hour; try --fijar-equipos.' if FIJAR else ''))

tol = 1e-3
both_cd = np.minimum(x[col('Pc')], x[col('Pd')]).max()
both_bs = np.minimum(x[col('Pb')], x[col('Ps')]).max()
x[col('w1')] = (x[col('Pc')] > tol).astype(float)
x[col('w3')] = (x[col('Pb')] > tol).astype(float)
status, gap = 'LP', None
if MODO == 'MILP':
    if both_cd <= tol and both_bs <= tol:
        status, gap = 'Optimal (LP relaxation is MILP-feasible)', 0.0
        print("The LP solution never charges and discharges, nor buys and sells, in the same hour: "
              "it is feasible for the MILP and therefore optimal (gap 0).")
    else:
        print(f"LP solution not MILP-feasible (max simultaneous charge/discharge {both_cd:.3f} kW, "
              f"buy/sell {both_bs:.3f} kW). Solving the MIP from the LP-based start...")
        hm = make_highs(True)
        hm.setOptionValue('time_limit', float(TIME_LIMIT)); hm.setOptionValue('mip_rel_gap', GAP)
        s0 = highspy.HighsSolution(); s0.col_value = list(x); s0.value_valid = True
        hm.setSolution(s0); hm.run()
        info = hm.getInfo()
        status = hm.modelStatusToString(hm.getModelStatus()); gap = info.mip_gap
        x = np.array(hm.getSolution().col_value)
        print(f"MILP: {status}, NPV {info.objective_function_value:,.2f}, bound {info.mip_dual_bound:,.2f}, gap {gap * 100:.4f} %")
T_SOLVE = time.time() - t0
print(f"Total time {time.time() - t0:,.1f} s")

# ── Results (annual quantities = average over the Y years) ─────────────────────
v = lambda b: x[col(b)]
Ppvinst, C, Pinv, SOC0 = x[iPpv], x[iC], x[iPinv], x[iSOC0]
Pbmax = {p: x[iPbmax[p]] for p in range(1, 7)}
PinvPV = Plinst + PmaxF + Pinv
Pb, Ps, Pc, Pd, Ppv, SOC = v('Pb'), v('Ps'), v('Pc'), v('Pd'), v('Ppv'), v('SOC')
Ppvmx = f_pv * Ppvinst * ppvu
Es = er * np.sum(lam * Ps) / Y
Eb = er * np.sum((lam + psi) * Pb) / Y
CP = float(sum(kappa[p] * Pbmax[p] for p in range(1, 7)))
OaM = OaMpv * Ppvinst + OaMbess * C
OPEX = CP + Eb + OaM + Cresp_year
OPEX0 = Eb0 + CP0
CF = Es + OPEX0 - OPEX
Io = BoP + Sc * (CAPEX_pv * Ppvinst + CAPEX_BESS * C + CAPEX_inverter * (Pinv + PinvPV))
Irep = c_repl * C
NPV = CF / crfe - Io - Irep
Wl, Wb, Ws = load.sum() / Y, Pb.sum() / Y, Ps.sum() / Y
Wc, Wd, wpv, wpvmx = Pc.sum() / Y, Pd.sum() / Y, Ppv.sum() / Y, Ppvmx.sum() / Y
LCOE = 1000 * (Io + Irep + OaM / crfe) / (Wl / crf)
G = 1000 * crf * (Eb + CP + Cresp_year) / (crfe * Wl)
Sv = 1000 * crf * Es / (crfe * Wl)
LCOEs = LCOE + G - Sv
LCOE0 = 1000 * OPEX0 * crf / (crfe * Wl)
# IRR from the constant escalated cash flow. With degradation the NPV, LCOE, LCOE_s and V are exact
# (equivalent-factor formulation), but the IRR depends on the timing of the declining cash flows and of
# the replacement, which the average-year model does not give: it is not reported (NaN).
TIRe = npf.irr([-Io] + [CF * (1 + e) ** k for k in range(n)]) * 100 if DEG == 'none' else float('nan')
peak = per <= 5
summary = [
    ("Conjunto", CONJUNTO, "-"), ("Solver", "HiGHS", "-"), ("Solve time", T_SOLVE, "s"), ("Columns", ncol, "-"), ("Rows", nrow, "-"), ("Binaries", 2 * N, "-"), ("Optimized contracting", not SIN_CONTR, "-"), ("Fixed design from", FIJAR or "", "-"), ("Cyclic SOC", CICLICO, "-"), ("LP algorithm", LP_ALG, "-"), ("Years", Y, "-"), ("Status", status, "-"),
    ("LP relaxation NPV bound", lp_obj, "USD"), ("MIP gap", gap if gap is not None else '', "-"),
    ("BESS capacity C", C, "kWh"), ("BESS inverter", Pinv, "kW"), ("PV capacity", Ppvinst, "kWp"),
    ("PV inverter", PinvPV, "kW"),
] + [(f"Contracted capacity P{p}", Pbmax[p], "kW") for p in range(1, 7)] + [
    ("Load energy Wl", Wl, "kWh/yr"), ("Energy bought Wb", Wb, "kWh/yr"), ("Energy sold Ws", Ws, "kWh/yr"),
    ("Energy bought in P1-P5", Pb[peak].sum() / Y, "kWh/yr"), ("Max purchase in P1-P5", Pb[peak].max(), "kW"),
    ("BESS charged Wc", Wc, "kWh/yr"), ("BESS discharged Wd", Wd, "kWh/yr"),
    ("PV generated wpvmx", wpvmx, "kWh/yr"), ("PV used wpv", wpv, "kWh/yr"), ("PV clipping", wpvmx - wpv, "kWh/yr"),
    ("Initial SOC", SOC0, "kWh"), ("Final SOC", SOC[-1], "kWh"),
    ("CAPEX I0", Io, "USD"), ("Battery replacement (PV)", Irep, "USD"), ("Degradation", DEG, "-"), ("Replacement cost factor", REPL_COST if DEG == "repl" else 0.0, "-"), ("f_pv", f_pv, "-"), ("f_bess", f_bess, "-"), ("Equivalent cycles per year", Wd / eff_d / (DoD * C) if C > 0 else 0.0, "-"), ("O&M of assets", OaM, "USD/yr"), ("Energy purchases Eb", Eb, "USD/yr"),
    ("Energy sales Es", Es, "USD/yr"), ("Capacity charges CP", CP, "USD/yr"),
    ("Purchases without project Eb0", Eb0, "USD/yr"), ("Capacity charges without project CP0", CP0, "USD/yr"),
    ("OPEX", OPEX, "USD/yr"), ("OPEX0", OPEX0, "USD/yr"), ("Cash flow CF", CF, "USD/yr"),
    ("NPV", NPV, "USD"), ("IRR escalated CF", TIRe, "%"),
    ("Asset LCOE (Wl)", LCOE, "USD/MWh"), ("Grid payments G", G, "USD/MWh"), ("Export revenue S", Sv, "USD/MWh"),
    ("Supply LCOE LCOE_s (Wl)", LCOEs, "USD/MWh"), ("Grid-only LCOE 0 (Wl)", LCOE0, "USD/MWh"),
    ("V = LCOE0 - LCOE_s", LCOE0 - LCOEs, "USD/MWh"), ("NPV*crf/Wl (check = V)", 1000 * NPV * crf / Wl, "USD/MWh"),
    ("crf", crf, "-"), ("crfe", crfe, "-"),
]
tag = f"{CONJUNTO}_{MODO}" + ("_ciclico" if CICLICO else "") + ("" if LP_ALG == "ipm" else f"_{LP_ALG}") + (f"_{'equipos' if SOLO_EQUIPOS else 'fijo'}-{FIJO_DE}" if FIJAR else "") + ("" if DEG == 'none' else f"_deg-{DEG}") + (f"{REPL_COST:g}" if DEG == 'repl' else "") + ("_sincontr" if SIN_CONTR else "")
with open(f'results_summary_multianual_{tag}.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(["Variable", "Value", "Unit"]); w.writerows(summary)

# Year-by-year results of the common design (each year valued alone, same capacities)
with open(f'results_by_year_multianual_{tag}.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(["Year", "PV generated kWh", "Bought kWh", "Sold kWh", "Bought in P1-P5 kWh", "Max purchase P1-P5 kW",
                "Mean spot EUR2024/MWh", "Eb USD", "Es USD", "Cash flow USD", "LCOE_s USD/MWh", "LCOE0 USD/MWh"])
    for k in range(Y):
        s = slice(k * 8760, (k + 1) * 8760)
        eb = er * np.sum((lam[s] + psi[s]) * Pb[s]); es = er * np.sum(lam[s] * Ps[s])
        eb0 = er * np.sum((lam[s] + psi[s]) * load[s])
        cf = es + eb0 + CP0 - (CP + eb + OaM + Cresp_year)
        g_k = 1000 * crf * (eb + CP) / (crfe * load[s].sum()); s_k = 1000 * crf * es / (crfe * load[s].sum())
        l0_k = 1000 * (eb0 + CP0) * crf / (crfe * load[s].sum())
        pk = peak[s]
        w.writerow([FIRST_YEAR + k, Ppvmx[s].sum(), Pb[s].sum(), Ps[s].sum(), Pb[s][pk].sum(), Pb[s][pk].max(),
                    1000 * lam[s].mean(), eb, es, cf, LCOE + g_k - s_k, l0_k])

if GUARDAR_HORARIO:
    with open(f'solution_multianual_{tag}.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(["Hour", "Periodo", "Pb", "Ppv", "Pd", "Ppvmax", "Ps", "Pc", "SOC", "SpotPrice"])
        for k in range(N):
            w.writerow([k + 1, per[k], f'{Pb[k]:.4f}', f'{Ppv[k]:.4f}', f'{Pd[k]:.4f}', f'{Ppvmx[k]:.4f}',
                        f'{Ps[k]:.4f}', f'{Pc[k]:.4f}', f'{SOC[k]:.4f}', lam[k]])

print("\nResults (annual values are averages over the years)")
for name, val, unit in summary:
    print(f"  {name:40s} {val:>16,.2f} {unit}" if isinstance(val, (float, np.floating)) else f"  {name:40s} {val!s:>16} {unit}")
print(f"\nWritten: results_summary_multianual_{tag}.csv, results_by_year_multianual_{tag}.csv"
      + (f", solution_multianual_{tag}.csv" if GUARDAR_HORARIO else ""))
