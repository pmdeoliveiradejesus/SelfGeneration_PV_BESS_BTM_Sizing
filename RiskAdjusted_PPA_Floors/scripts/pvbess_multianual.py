#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Optimal sizing and dispatch of behind-the-meter PV + BESS with contracted power per tariff period,
over Y chronological years (MILP, or MISOCP with the 6.1TD excess-power term). One script, two solvers.

Extends J. Energy Storage 180 (2026) 124014 (De Oliveira-De Jesus, Salas, Yusta). With the published
input files ('publicado'), no cyclic SOC, no degradation and the hard contracted-power cap, it
reproduces the published NPV of 3,623,548.51 US$.

Usage:
    python pvbess_multianual.py <set> [options]
Sets: publicado (synthetic year 2024) | 17years (2007-2023) | any set built by construir_factorial.py
      (sint17, pv17_p2024, 15years, y2007 ... y2023, 17years_aj)
Options:
    --solver=gurobi|highs      default gurobi
    --nociclico                no cyclic SOC condition (published model). Default: SOC_T >= SOC_0
    --excesos                  6.1TD excess-power term instead of the hard cap P_b <= P_k (Circular 3/2020
                               as amended by Circular 1/2025): F = sum_p tep_p sqrt(sum_j (Pd_j - Pc_p)^2) per
                               month; exact second-order cone with Gurobi, linear upper bound (L1) with HiGHS
    --deg=none|lin             degradation (default none). 'lin': PV d_pv/yr, BESS d_b/yr (calendar+cycle),
                               cycle-life cap, end-of-life rule and OPTIONAL battery replacement at mid-life
                               (binary decision), with escalation and salvage value
    --repl=auto|no|yes         replacement decision with --deg=lin (default auto = optimized)
    --sin-contratacion         P1-P5 fixed at the feeder limit (no optimized contracting)
    --fijar=<summary.csv>      fix PV, BESS, inverter and P1-P5 of a previous run (dispatch only)
    --fijar-equipos=<csv>      fix PV, BESS and inverter only
    --n=23                     project life in years (default 20); with --cronologico it must equal the data years
    --cronologico              project year k uses data year k, exact degradation per year
    --cap-pv=x --cap-bess=y    ex-post mode: fixed capacity factors (no cycle cap, no replacement)
    --ciclos-anuales=300       cap on equivalent cycles per year (used when evaluating fixed designs)
    --mbess=5                  BESS inverter bound = k x feeder limit (default 5; also the big-M)
    sensitivity: --db=0.015 --dpv=0.005 --ncyc=6000 --eol=0.70 --rho=1.0 --cbess=185 --i=0.077
    --sin-horario              do not write the hourly solution
    --tag=<suffix>             extra suffix for the output files
    --riesgo=cvar:<beta>:<lam>[:dev] max (1-lam) E[NPV] + lam CVaR_beta(NPV_y), scenario = data year (multi-year sets);
                               ':dev' = CVaR of the cost of supply only (developer of a full-supply PPA)
    --riesgo=regret            min max_y (NPVopt_y - NPV_y); NPVopt_y from --regret-ref (default y-year optima)
    --kpot=a                   scale capacity tariffs and excess-power term (divergence sweep)
    --precio-nivel=a --precio-dif=b   spot price lam' = a (daily mean + b (lam - daily mean))
Outputs: results_summary_<tag>.csv, results_by_year_<tag>.csv, solution_<tag>.csv.gz, <solver>_<tag>.log
"""
import sys, re, csv, time, gzip
import numpy as np
import scipy.sparse as sp
import numpy_financial as npf
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ── Command line ───────────────────────────────────────────────────────────────
ARGS = sys.argv[1:]
def opt(name, default=None, cast=str):
    for a in ARGS:
        if a.startswith(f'--{name}='):
            return cast(a.split('=', 1)[1])
    return default
flag = lambda name: f'--{name}' in ARGS
POS = [a for a in ARGS if not a.startswith('--')]
CONJUNTO = POS[0] if POS else 'publicado'
SOLVER = opt('solver', 'gurobi').lower()
CICLICO = not flag('nociclico')
EXC_MODE = 'exact' if flag('excesos') else opt('excesos', None)   # --excesos (exact cone) or --excesos=l1
EXC = EXC_MODE is not None
assert EXC_MODE in (None, 'exact', 'l1'), EXC_MODE
ARRANQUE = opt('arranque')                      # MIP start from a previous run (its results_summary CSV)
DEG = opt('deg', 'none')
REPL = opt('repl', 'auto')
SIN_CONTR = flag('sin-contratacion')
FIJAR = opt('fijar') or opt('fijar-equipos')
SOLO_EQUIPOS = opt('fijar-equipos') is not None
CAP_PV, CAP_BESS = opt('cap-pv', None, float), opt('cap-bess', None, float)
SIN_PV, SIN_BESS = flag('sin-pv'), flag('sin-bess')     # ablation: no PV array / no battery
TAX_X, TOLL_X = opt('tasa-export', 0.0, float), opt('peaje-gen', 0.0, float)   # export tax (fraction), generation toll (EUR/MWh)
HORARIO = not flag('sin-horario')
EXTRA = opt('tag', '')
CRONO = flag('cronologico')     # project year k = data year k (needs n = 20 years of data)
RIESGO = opt('riesgo', None)    # cvar:<beta>:<lambda>  or  regret   (scenario = data year, multi-year sets only)
KPOT = opt('kpot', 1.0, float)  # scale of the capacity tariffs and of the excess-power term (divergence sweep)
PNIV = opt('precio-nivel', 1.0, float)   # spot price level multiplier
PDIF = opt('precio-dif', 1.0, float)     # multiplier of the deviation of the spot price from its daily mean
TIME_LIMIT, GAP = opt('tlim', 6 * 3600, float), opt('gap', 1e-4, float)
assert SOLVER in ('gurobi', 'highs') and DEG in ('none', 'lin') and REPL in ('auto', 'no', 'yes')

# ── Data ───────────────────────────────────────────────────────────────────────
if CONJUNTO == 'publicado':
    paths = {'lambda': 'lambda_spain_localtime.inc', 'psi': 'psi.inc', 'Plu': 'PluDataCenter.inc',
             'Ppvu': 'PpvuMadridSarah20052023_localtime.inc', 'periodo': 'periodo.inc'}
else:
    paths = {'lambda': f'lambda_spain_localtime_{CONJUNTO}.inc', 'psi': f'psi_{CONJUNTO}.inc',
             'Plu': f'PluDataCenter_{CONJUNTO}.inc',
             'Ppvu': f'PpvuMadridSarah20052023_localtime{CONJUNTO}.inc', 'periodo': f'periodo_{CONJUNTO}.inc'}
YEARS_OF = {'publicado': [2024], '17years': list(range(2007, 2024)), 'sint17': list(range(2007, 2024)),
            'pv17_p2024': list(range(2007, 2024)), '17years_aj': list(range(2007, 2024)),
            '15years': [y for y in range(2007, 2024) if y not in (2021, 2022)],
            'futuro': list(range(2028, 2048)), 'futuro_tmy': list(range(2028, 2048))}
m_ = re.fullmatch(r'y(\d{4})', CONJUNTO)
if m_:
    YEARS_OF[CONJUNTO] = [int(m_.group(1))]
m_ = re.fullmatch(r'y(\d{4})_(\d{4})', CONJUNTO)
if m_:
    YEARS_OF[CONJUNTO] = list(range(int(m_.group(1)), int(m_.group(2)) + 1))


def read_inc(path):
    txt = open(path, encoding='utf-8').read().replace('\r', '\n')
    pairs = re.findall(r'^\s*t(\d+)\s+([-0-9.Ee+]+)', txt, re.M)
    v = np.zeros(max(int(k) for k, _ in pairs))
    for k, x in pairs:
        v[int(k) - 1] = float(x)
    return v


S = {k: read_inc(p) for k, p in paths.items()}
TEST_H = opt('test-horas', None, int)              # syntax test on the first hours (size-limited licences)
if TEST_H:
    S = {k: v[:TEST_H] for k, v in S.items()}
N = len(S['periodo'])
assert all(len(v) == N for v in S.values()), {k: len(v) for k, v in S.items()}
assert TEST_H or N % 8760 == 0, N
Y = max(1, N // 8760)
if CONJUNTO.startswith('futuro'):                     # forecast sets: data years 2028, 2029, ...
    YEARS_OF[CONJUNTO] = list(range(2028, 2028 + Y))
YEARS = YEARS_OF.get(CONJUNTO, list(range(1, Y + 1)))
assert len(YEARS) == Y, (CONJUNTO, Y)
lam, psi, plu, ppvu = S['lambda'], S['psi'], S['Plu'], S['Ppvu']
if PNIV != 1.0 or PDIF != 1.0:                       # lam' = a * (daily mean + b * (lam - daily mean))
    _dm = np.repeat(lam[:N - N % 24].reshape(-1, 24).mean(1), 24)
    _dm = np.concatenate([_dm, np.full(N - len(_dm), lam[len(_dm):].mean() if N > len(_dm) else 0.0)])
    lam = PNIV * (_dm + PDIF * (lam - _dm))
per = S['periodo'].astype(int)
_days = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
month = np.tile(np.repeat(np.arange(12), np.array(_days) * 24), Y)[:N]      # month of each hour (0-11)
yidx = np.repeat(np.arange(Y), 8760)[:N]

# ── Parameters (published model) ───────────────────────────────────────────────
Plinst = 1000.0; PmaxF = Plinst
eff_c = 0.9624; eff_d = 0.9624; DoD = 0.90
er = 1.1; BoP = 0; Sc = 1.2
OaMpv = 12.5; OaMbess = 5.9
CAPEX_pv = opt('cpv', 388.0, float); CAPEX_BESS = opt('cbess', 185.0, float); CAPEX_inverter = 48
i = opt('i', 0.077, float); n = opt('n', 20, int); e = 0.025   # --n=: project life (years)
ir = (i - e) / (1 + e)
crf = (i * (i + 1) ** n) / ((i + 1) ** n - 1)
crfe = (1 + e) * (ir * (ir + 1) ** n) / ((ir + 1) ** n - 1)
MB_MULT = opt('mbess', 5.0, float)       # --mbess=k: BESS inverter bound (and big-M) = k x feeder limit
M_bess = MB_MULT * Plinst               # big-M; also imposed as an explicit bound on the BESS inverter
C_MAX = 50000.0                         # kWh, upper bound on battery capacity (never binding)
kappa = np.array([0, 28.79187, 15.07764, 6.55917, 5.17209, 1.93281, 0.91609]) * er * KPOT   # US$/kW-yr
# 6.1TD excess-power term tep_p (EUR/kW), metering types 1-3, CNMC resolution of the Circular 1/2025 (from 1 Apr 2025)
TEP = np.array([0, 3.332942, 1.762138, 0.491658, 0.299575, 0.011745, 0.010432]) * er * KPOT
socmax, socmin = (1 - DoD) / 2 + DoD, (1 - DoD) / 2

# ── Degradation ────────────────────────────────────────────────────────────────
# Discounted-equivalent capacity factors f = sum_k c_k q^k / sum_k q^k, q = (1+e)/(1+i), k = 1..n,
# with c_k the capacity in year k relative to new and the age at the start of year k equal to k-1.
D_PV = opt('dpv', 0.005, float); D_B = opt('db', 0.015, float); N_CYC = opt('ncyc', 6000.0, float)
EOL = opt('eol', 0.70, float); RHO = opt('rho', 1.0, float); R_Y = n // 2
q = (1 + e) / (1 + i); w_ = q ** np.arange(1, n + 1)
fq = lambda c: float(np.sum(c * w_) / w_.sum())
age = np.arange(n)
f_pv, f_b0, f_b1 = 1.0, 1.0, 1.0
c_repl = 0.0
if DEG == 'lin':
    f_pv = fq(1 - D_PV * age)
    f_b0 = fq(1 - D_B * age)                                  # one battery for n years
    f_b1 = fq(1 - D_B * (age % R_Y))                          # replaced at the start of year R_Y + 1
    life2 = (1 - EOL) / D_B                                   # years to end of life of the new battery
    salvage = max(0.0, 1 - (n - R_Y) / life2)                 # remaining fraction at year n
    unit = RHO * Sc * CAPEX_BESS                              # cost of the new battery, today's real money
    c_repl = unit * (q ** R_Y - salvage * q ** n)             # escalated at e like all cash flows, PV at year 0
    soh_n = 1 - D_B * (n - 1)
    if soh_n < EOL and REPL == 'no':
        print(f'Warning: without replacement the battery ends at {soh_n:.0%} < end of life {EOL:.0%}')
    if soh_n < EOL and REPL == 'auto':
        REPL = 'yes'                                          # end-of-life rule forces the replacement
if CAP_PV is not None:
    f_pv = CAP_PV
if CAP_BESS is not None:
    f_b0 = CAP_BESS
EXPOST = CAP_PV is not None or CAP_BESS is not None
USE_REPL = DEG == 'lin' and REPL != 'no' and not EXPOST
a_k = (1 + e) ** np.arange(n) / (1 + i) ** np.arange(1, n + 1)       # PV factor of the escalated cash flow of year k
if CRONO:
    assert Y == n and not EXPOST, 'chronological mode needs exactly n years of data'
    if DEG == 'lin':                                                  # exact capacities of each project year
        f_pv = (1 - D_PV * age)[yidx]
        f_b0 = (1 - D_B * age)[yidx]
        f_b1 = (1 - D_B * (age % R_Y))[yidx]
    WH = a_k[yidx]                                                    # weight of each hour in the NPV
else:
    WH = np.full(N, 1.0 / (Y * crfe))
s0 = lambda f_: float(np.atleast_1d(f_)[0])                           # year-1 value for the initial SOC
print(f"Set {CONJUNTO} ({Y} years), solver {SOLVER}, cyclic {CICLICO}, excess term {EXC}, degradation {DEG}"
      + (' (chronological, exact capacities)' if CRONO else '')
      + (f": f_pv {np.mean(f_pv):.4f}, f_bess {np.mean(f_b0):.4f} / {np.mean(f_b1):.4f} with replacement, replacement {REPL}, "
         f"net replacement cost {c_repl:.1f} US$/kWh" if DEG == 'lin' else ''))

# ── Variable layout ────────────────────────────────────────────────────────────
blocks = ['SOC', 'Ppv', 'Pd', 'Pc', 'Pb', 'Ps', 'w1', 'w3'] + (['X'] if EXC else [])
B = {b: k * N for k, b in enumerate(blocks)}
sc = len(blocks) * N
iPpv, iC, iPinv, iSOC0 = sc, sc + 1, sc + 2, sc + 3
iPbmax = {p: sc + 3 + p for p in range(1, 7)}
iCrep, iZ = sc + 10, sc + 11
nxt = sc + 12
t = np.arange(N)
col = lambda b: B[b] + t
groups = []                                                   # (period, hours) per year-month-period
if EXC:
    key = (yidx * 12 + month) * 7 + per
    order = np.argsort(key, kind='stable')
    ks, starts = np.unique(key[order], return_index=True)
    bounds = list(starts) + [N]
    for g, kk in enumerate(ks):
        groups.append((int(kk % 7), order[bounds[g]:bounds[g + 1]]))
    iE0 = nxt; nxt += len(groups)
ncol = nxt

cost = np.zeros(ncol)
lamX = lam * (1 - TAX_X) - TOLL_X / 1000.0                 # export value net of tax and generation toll
cost[col('Ps')] = er * lamX * WH
cost[col('Pb')] = -er * (lam + psi) * WH
for p in range(1, 7):
    cost[iPbmax[p]] = -kappa[p] / crfe
cost[iPpv] = -OaMpv / crfe - Sc * CAPEX_pv
cost[iC] = -OaMbess / crfe - Sc * CAPEX_BESS
cost[iPinv] = -2 * Sc * CAPEX_inverter                       # BESS inverter + PV inverter (= Plinst + PmaxF + Pinv)
cost[iCrep] = -c_repl
if EXC:                                                       # quarter-hours = hourly value x4 -> sqrt factor 2
    for g, (p, hrs) in enumerate(groups):
        cost[iE0 + g] = -2 * TEP[p] * WH[hrs[0]]
load = Plinst * plu
Eb0 = er * np.sum((lam + psi) * load) / Y
CP0 = kappa[1:].sum() * PmaxF
offset = er * np.sum((lam + psi) * load * WH) + CP0 / crfe - (0 if SIN_PV else Sc * CAPEX_inverter * (Plinst + PmaxF)) - BoP
if SIN_PV:
    cost[iPinv] = -Sc * CAPEX_inverter                          # no PV inverter without PV

lb = np.zeros(ncol); ub = np.full(ncol, np.inf)
ub[col('w1')] = 1; ub[col('w3')] = 1
ub[iPinv] = M_bess; ub[iC] = C_MAX
lb[iPbmax[6]] = ub[iPbmax[6]] = PmaxF
if SIN_PV:
    ub[iPpv] = 0
if SIN_BESS:
    ub[iC] = 0; ub[iPinv] = 0
ub[iZ] = 1 if USE_REPL else 0
if REPL == 'yes' and USE_REPL:
    lb[iZ] = 1
if not USE_REPL:
    ub[iCrep] = 0
if SIN_CONTR:
    for p in range(1, 6):
        lb[iPbmax[p]] = ub[iPbmax[p]] = PmaxF
FIJO_DE = ''
if FIJAR:
    _d = {r['Variable']: r['Value'] for r in csv.DictReader(open(FIJAR, encoding='utf-8'))}
    FIJO_DE = _d.get('Tag', _d.get('Conjunto', 'x'))
    for _j, _k in [(iPpv, 'PV capacity'), (iC, 'BESS capacity C'), (iPinv, 'BESS inverter')] + \
                  ([] if SOLO_EQUIPOS else [(iPbmax[p], f'Contracted capacity P{p}') for p in range(1, 6)]):
        lb[_j] = ub[_j] = float(_d[_k])

rows, cols, vals, rlo, rup = [], [], [], [], []
r0 = [0]
inf = np.inf


def add(block_terms, lo, up, n_rows=N):
    rr = r0[0] + np.arange(n_rows)
    for c, v in block_terms:
        rows.append(rr); cols.append(np.broadcast_to(c, (n_rows,)).copy())
        vals.append(np.broadcast_to(np.asarray(v, float), (n_rows,)).copy())
    rlo.append(np.broadcast_to(np.asarray(lo, float), (n_rows,)).copy())
    rup.append(np.broadcast_to(np.asarray(up, float), (n_rows,)).copy())
    r0[0] += n_rows


def add_row(cidx, cval, lo, up):
    rows.append(np.full(len(cidx), r0[0])); cols.append(np.asarray(cidx)); vals.append(np.asarray(cval, float))
    rlo.append(np.array([lo], float)); rup.append(np.array([up], float)); r0[0] += 1


add([(col('Pd'), 1), (col('Pb'), 1), (col('Ppv'), 1), (col('Pc'), -1), (col('Ps'), -1)], load, load)  # balance
add([(col('Ppv'), 1), (iPpv, -f_pv * ppvu)], -inf, 0)                                     # PV availability
prev = np.where(t == 0, iSOC0, B['SOC'] + t - 1)
add([(col('SOC'), 1), (prev, -1), (col('Pc'), -eff_c), (col('Pd'), 1 / eff_d)], 0, 0)       # SOC dynamics
add([(col('Pc'), 1), (iPinv, -1)], -inf, 0)
add([(col('Pd'), 1), (iPinv, -1)], -inf, 0)
add([(col('Pc'), 1), (col('w1'), -M_bess)], -inf, 0)
add([(col('Pd'), 1), (col('w1'), M_bess)], -inf, M_bess)
add([(col('Pb'), 1), (col('w3'), -PmaxF)], -inf, 0)
add([(col('Ps'), 1), (col('w3'), PmaxF)], -inf, PmaxF)
# usable window: SOC <= socmin*C + DoD*(f_b0*C + (f_b1 - f_b0)*Crep)
add([(col('SOC'), 1), (iC, -(socmin + DoD * f_b0)), (iCrep, -DoD * (f_b1 - f_b0))], -inf, 0)
add([(col('SOC'), 1), (iC, -socmin)], 0, inf)
Pk_of = np.array([iPbmax[p] for p in per])
if EXC:
    add([(col('Pb'), 1), (Pk_of, -1), (col('X'), -1)], -inf, 0)                           # X_t >= P_b,t - P_k,p
else:
    add([(col('Pb'), 1), (Pk_of, -1)], -inf, 0)                                            # hard cap
for p in range(1, 6):
    add([(iPbmax[p + 1], 1), (iPbmax[p], -1)], 0, inf, 1)
add([(iPinv, 1), (iC, -2.0)], -inf, 0, 1)
add([(iPinv, 1), (iC, -0.1)], 0, inf, 1)
add([(iSOC0, 1), (iC, -(socmin + DoD * s0(f_b0))), (iCrep, -DoD * (s0(f_b1) - s0(f_b0)))], -inf, 0, 1)
add([(iSOC0, 1), (iC, -socmin)], 0, inf, 1)
if CICLICO:
    add([(B['SOC'] + N - 1, 1), (iSOC0, -1)], 0, inf, 1)
if DEG == 'lin' and not EXPOST:   # lifetime battery-side discharge <= N_CYC * DoD * (C + Crep)
    add_row(np.append(col('Pd'), [iC, iCrep]), np.append(np.full(N, (1.0 if CRONO else n / Y) / eff_d), [-N_CYC * DoD, -N_CYC * DoD]), -inf, 0)
CYC_Y = opt('ciclos-anuales', None, float)   # fixed-design evaluation: equivalent cycles per year <= CYC_Y
if CYC_Y:
    add_row(np.append(col('Pd'), iC), np.append(np.full(N, 1.0 / eff_d), -CYC_Y * DoD * Y), -inf, 0)
if USE_REPL:                      # Crep = z * C (McCormick, exact with binary z)
    add_row([iCrep, iC], [1, -1], -inf, 0)
    add_row([iCrep, iZ], [1, -C_MAX], -inf, 0)
    add_row([iCrep, iC, iZ], [1, -1, -C_MAX], -C_MAX, inf)
if EXC and (SOLVER == 'highs' or EXC_MODE == 'l1'):   # linear upper bound of the norm: E_g >= sum X_t
    for g, (p, hrs) in enumerate(groups):
        add_row(np.append(B['X'] + hrs, iE0 + g), np.append(-np.ones(len(hrs)), 1.0), 0, inf)

# ── Risk objectives: scenario = data year y, NPV_y = NPV if year y were repeated over the life ──────
# NPV_y(x) = a_y . x + off_y, with the hourly and excess terms of year y scaled by Y and the design terms
# common; sum_y NPV_y / Y is the expected-NPV objective above.
DESIGN_COLS = [iPpv, iC, iPinv, iCrep] + [iPbmax[p] for p in range(1, 7)]
NPVY_ROWS = None
if RIESGO:
    assert Y > 1 and not CRONO, '--riesgo needs a multi-year (non-chronological) set'
    hourly_cols = [col('Ps'), col('Pb')]
    off_common = CP0 / crfe - (0 if SIN_PV else Sc * CAPEX_inverter * (Plinst + PmaxF)) - BoP
    NPVY_ROWS = []
    for y in range(Y):
        hy = np.where(yidx == y)[0]
        cidx = [B['Ps'] + hy, B['Pb'] + hy]
        cval = [cost[B['Ps'] + hy] * Y, cost[B['Pb'] + hy] * Y]
        if EXC:
            gy = [g for g, (p, hrs) in enumerate(groups) if yidx[hrs[0]] == y]
            cidx.append(iE0 + np.array(gy)); cval.append(cost[iE0 + np.array(gy)] * Y)
        cidx.append(np.array(DESIGN_COLS)); cval.append(cost[DESIGN_COLS])
        off_y = er * np.sum((lam[hy] + psi[hy]) * load[hy] * WH[hy]) * Y + off_common
        NPVY_ROWS.append((np.concatenate(cidx), np.concatenate(cval), off_y))
    extra = Y + 1                                            # eta (or r) and u_y
    iEta = ncol; iU = ncol + 1
    ncol += extra
    cost = np.append(cost, np.zeros(extra)); lb = np.append(lb, np.zeros(extra)); ub = np.append(ub, np.full(extra, np.inf))
    integer_extra = extra
    lb[iEta] = -np.inf
    if RIESGO.startswith('cvar'):
        _parts = RIESGO.split(':'); beta, lamb = float(_parts[1]), float(_parts[2])
        DEV = len(_parts) > 3 and _parts[3] == 'dev'
        if DEV:   # developer of a full-supply PPA: risk on the cost of supply only, the grid-only cost of each year is replaced by its mean
            _mo = np.mean([o for _, _, o in NPVY_ROWS])
            NPVY_ROWS = [(ci, cv, _mo) for ci, cv, _ in NPVY_ROWS]
        cost[:iEta] *= (1 - lamb); offset *= (1 - lamb)
        cost[iEta] = lamb; cost[iU:iU + Y] = -lamb / ((1 - beta) * Y)
        for y, (ci, cv, off_y) in enumerate(NPVY_ROWS):          # u_y >= eta - NPV_y
            add_row(np.concatenate([ci, [iU + y, iEta]]), np.concatenate([cv, [1.0, -1.0]]), -off_y, inf)
        RTAG = f'_cvar{beta:g}-{lamb:g}' + ('dev' if DEV else '')
    elif RIESGO == 'check':                                    # rows only, objective unchanged (test)
        ub[iEta:iEta + extra] = 0; lb[iEta] = 0
        RTAG = '_chk'
    elif RIESGO == 'regret':
        EPS = 0.01
        ref = opt('regret-ref', 'results_summary_y{}_excl1_deg_gurobi.csv')
        NPVopt = []
        for yy in YEARS:
            _d = {r['Variable']: r['Value'] for r in csv.DictReader(open(ref.format(yy), encoding='utf-8'))}
            NPVopt.append(float(_d['NPV']))
        cost[:iEta] *= EPS; offset *= EPS; cost[iEta] = -1.0     # max -r + EPS * E[NPV]
        ub[iU:iU + Y] = 0
        for y, (ci, cv, off_y) in enumerate(NPVY_ROWS):          # r >= NPVopt_y - NPV_y
            add_row(np.concatenate([ci, [iEta]]), np.concatenate([cv, [1.0]]), NPVopt[y] - off_y, inf)
        RTAG = '_regret'
    else:
        sys.exit(f'unknown --riesgo={RIESGO}')

nrow = r0[0]
A = sp.csc_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(nrow, ncol))
A.sum_duplicates()
nbin = 2 * N + (1 if USE_REPL else 0)
print(f"{ncol:,} columns ({nbin:,} binary), {nrow:,} linear rows, {len(groups)} norm constraints, {A.nnz:,} nonzeros")
rl, ru = np.concatenate(rlo), np.concatenate(rup)
integer = np.zeros(ncol, bool)
integer[B['w1']:B['w1'] + N] = True; integer[B['w3']:B['w3'] + N] = True; integer[iZ] = USE_REPL

tag = (CONJUNTO + ('_nc' if not CICLICO else '') + (('_excl1' if EXC_MODE == 'l1' else '_exc') if EXC else '') + ('_deg' if DEG == 'lin' else '') + ('_crono' if CRONO else '')
       + ('' if REPL == 'auto' or DEG == 'none' else f'_repl{REPL}') + ('_sc' if SIN_CONTR else '') + (f'_tx{TAX_X:g}-{TOLL_X:g}' if TAX_X or TOLL_X else '') + ('_sinpv' if SIN_PV else '') + ('_sinbess' if SIN_BESS else '')
       + (f"_{'eq' if SOLO_EQUIPOS else 'fx'}-{FIJO_DE}" if FIJAR else '')
       + (f'_cap{f_pv:.3f}-{f_b0:.3f}' if EXPOST else '') + (f'_n{n}' if n != 20 else '') + (f'_mb{MB_MULT:g}' if MB_MULT != 5.0 else '') + (f'_cy{CYC_Y:g}' if CYC_Y else '') + (RTAG if RIESGO else '') + (f'_kp{KPOT:g}' if KPOT != 1.0 else '') + (f'_pl{PNIV:g}' if PNIV != 1.0 else '') + (f'_pd{PDIF:g}' if PDIF != 1.0 else '') + (f'_{EXTRA}' if EXTRA else '') + f'_{SOLVER}')

# ── Solve ──────────────────────────────────────────────────────────────────────
t0 = time.time()
if SOLVER == 'gurobi':
    import gurobipy as gp
    from gurobipy import GRB
    m = gp.Model('pvbess')
    m.Params.LogFile = f'gurobi_{tag}.log'
    m.Params.TimeLimit = float(TIME_LIMIT); m.Params.MIPGap = GAP
    m.Params.Method = opt('method', 2, int)
    if opt('xbasis', None, int):
        m.Params.CrossoverBasis = 1                             # slower but numerically safer crossover
    if opt('numfocus', None, int):
        m.Params.NumericFocus = opt('numfocus', None, int)
    vt = np.where(integer, GRB.BINARY, GRB.CONTINUOUS)
    xv = m.addMVar(ncol, lb=np.clip(lb, -GRB.INFINITY, GRB.INFINITY), ub=np.clip(ub, -GRB.INFINITY, GRB.INFINITY),
                   obj=cost, vtype=vt)
    m.ModelSense = GRB.MAXIMIZE; m.ObjCon = float(offset)
    Ar = A.tocsr()
    eq = np.isfinite(rl) & np.isfinite(ru) & (np.abs(ru - rl) < 1e-12)
    ge = np.isfinite(rl) & ~eq; le = np.isfinite(ru) & ~eq
    if eq.any(): m.addMConstr(Ar[eq], xv, '=', rl[eq])
    if ge.any(): m.addMConstr(Ar[ge], xv, '>', rl[ge])
    if le.any(): m.addMConstr(Ar[le], xv, '<', ru[le])
    if EXC and EXC_MODE == 'exact':                           # E_g = || X_g ||_2  (second-order cone)
        xl = xv.tolist()
        for g, (p, hrs) in enumerate(groups):
            m.addGenConstrNorm(xl[iE0 + g], [xl[B['X'] + h] for h in hrs], 2.0)
    if ARRANQUE:                                              # MIP start from a previous solution
        _d = {r['Variable']: r['Value'] for r in csv.DictReader(open(ARRANQUE, encoding='utf-8'))}
        import pandas as _pd
        _s = _pd.read_csv(ARRANQUE.replace('results_summary_', 'solution_').replace('.csv', '.csv.gz'))
        x0 = np.zeros(ncol)
        for _b, _c in [('Pb', 'Pb'), ('Ps', 'Ps'), ('Pc', 'Pc'), ('Pd', 'Pd'), ('Ppv', 'Ppv'), ('SOC', 'SOC')]:
            x0[col(_b)] = _s[_c].to_numpy()
        x0[col('w1')] = (x0[col('Pc')] > 1e-6).astype(float); x0[col('w3')] = (x0[col('Pb')] > 1e-6).astype(float)
        x0[iPpv], x0[iC], x0[iPinv] = float(_d['PV capacity']), float(_d['BESS capacity C']), float(_d['BESS inverter'])
        x0[iSOC0] = float(_d['Initial SOC']); x0[iZ] = round(float(_d['Battery replaced (z)'])); x0[iCrep] = x0[iZ] * x0[iC]
        for p in range(1, 7):
            x0[iPbmax[p]] = float(_d[f'Contracted capacity P{p}'])
        if EXC:
            x0[col('X')] = np.maximum(0, x0[col('Pb')] - x0[Pk_of])
            for g, (p, hrs) in enumerate(groups):
                x0[iE0 + g] = np.linalg.norm(x0[B['X'] + hrs])
        xv.Start = x0
        print(f'MIP start from {ARRANQUE}')
    m.optimize()
    if m.SolCount == 0:
        sys.exit(f'Gurobi found no solution (status {m.Status}).')
    x = np.array(xv.X)
    status = {GRB.OPTIMAL: 'Optimal', GRB.TIME_LIMIT: 'Time limit'}.get(m.Status, f'status {m.Status}')
    gap, bound, nodes = m.MIPGap if m.IsMIP else 0.0, m.ObjBound if m.IsMIP else m.ObjVal, m.NodeCount if m.IsMIP else 0
else:
    import highspy
    lp = highspy.HighsLp()
    lp.num_col_, lp.num_row_ = ncol, nrow
    lp.col_cost_, lp.col_lower_, lp.col_upper_ = cost, lb, ub
    lp.row_lower_, lp.row_upper_ = rl, ru
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_, lp.a_matrix_.index_, lp.a_matrix_.value_ = A.indptr, A.indices, A.data
    lp.sense_ = highspy.ObjSense.kMaximize; lp.offset_ = offset
    # (1) LP relaxation by dual simplex. (2) If it never charges and discharges, nor buys and sells, in the
    # same hour, it is MILP-optimal. (3) Otherwise MIP from the LP-based start. With an optimized
    # replacement (binary z), both z = 0 and z = 1 are solved this way and the best is kept.
    def solve_highs(zval):
        lb_, ub_ = lb.copy(), ub.copy()
        if zval is not None:
            lb_[iZ] = ub_[iZ] = zval
            if zval == 0:
                ub_[iCrep] = 0
        lp.col_lower_, lp.col_upper_ = lb_, ub_
        lp.integrality_ = [highspy.HighsVarType.kContinuous] * ncol
        h = highspy.Highs()
        h.setOptionValue('log_file', f'highs_{tag}.log')
        h.setOptionValue('solver', 'simplex'); h.setOptionValue('simplex_strategy', 1)
        h.passModel(lp); h.run()
        st = h.getModelStatus()
        if st != highspy.HighsModelStatus.kOptimal:
            return None
        x = np.array(h.getSolution().col_value); bound = h.getInfo().objective_function_value
        tol = 1e-3
        both = max(np.minimum(x[col('Pc')], x[col('Pd')]).max(), np.minimum(x[col('Pb')], x[col('Ps')]).max())
        x[col('w1')] = (x[col('Pc')] > tol).astype(float); x[col('w3')] = (x[col('Pb')] > tol).astype(float)
        if both <= tol:
            return x, 'Optimal (LP relaxation is MILP-feasible)', 0.0, bound, 0, h.getInfo().objective_function_value
        print(f'LP not MILP-feasible (simultaneous flows {both:.3f} kW); MIP from LP-based start')
        lp.integrality_ = [highspy.HighsVarType.kInteger if b else highspy.HighsVarType.kContinuous for b in integer]
        hm = highspy.Highs()
        hm.setOptionValue('log_file', f'highs_{tag}.log')
        hm.setOptionValue('time_limit', float(TIME_LIMIT)); hm.setOptionValue('mip_rel_gap', GAP)
        hm.passModel(lp)
        s0 = highspy.HighsSolution(); s0.col_value = list(x); s0.value_valid = True
        hm.setSolution(s0); hm.run()
        st = hm.getModelStatus()
        if st not in (highspy.HighsModelStatus.kOptimal, highspy.HighsModelStatus.kTimeLimit):
            return None
        info = hm.getInfo()
        return (np.array(hm.getSolution().col_value), hm.modelStatusToString(st), info.mip_gap, info.mip_dual_bound,
                info.mip_node_count, info.objective_function_value)
    cand = [solve_highs(0), solve_highs(1)] if (USE_REPL and REPL == 'auto') else [solve_highs(1 if (USE_REPL and REPL == 'yes') else None)]
    cand = [c_ for c_ in cand if c_ is not None]
    if not cand:
        sys.exit('HiGHS: no feasible solution' + (' (fixed P1-P5 too low? try --fijar-equipos)' if FIJAR else ''))
    x, status, gap, bound, nodes, _ = max(cand, key=lambda c_: c_[5])
T_SOLVE = time.time() - t0
print(f'{SOLVER}: {status}, {T_SOLVE:,.1f} s, gap {gap:.2e}, nodes {nodes}')

# ── Results (annual quantities = average over the Y years) ─────────────────────
v = lambda b: x[col(b)]
Ppvinst, C, Pinv, SOC0, Crep, z = x[iPpv], x[iC], x[iPinv], x[iSOC0], x[iCrep], x[iZ]
Pbmax = {p: x[iPbmax[p]] for p in range(1, 7)}
PinvPV = 0.0 if SIN_PV else Plinst + PmaxF + Pinv
Pb, Ps, Pc, Pd, Ppv, SOC = v('Pb'), v('Ps'), v('Pc'), v('Pd'), v('Ppv'), v('SOC')
Xs = v('X') if EXC else np.zeros(N)
Ppvmx = f_pv * Ppvinst * ppvu
Es = er * np.sum(lamX * Ps) / Y
Eb = er * np.sum((lam + psi) * Pb) / Y
CP = float(sum(kappa[p] * Pbmax[p] for p in range(1, 7)))
EXC_COST = (sum(2 * TEP[p] * np.linalg.norm(Xs[hrs]) for p, hrs in groups) / Y) if EXC else 0.0   # exact norm
OaM = OaMpv * Ppvinst + OaMbess * C
OPEX = CP + Eb + EXC_COST + OaM
OPEX0 = Eb0 + CP0
CF = Es + OPEX0 - OPEX
Io = BoP + Sc * (CAPEX_pv * Ppvinst + CAPEX_BESS * C + CAPEX_inverter * (Pinv + PinvPV))
Irep = c_repl * Crep
NPV = CF / crfe - Io - Irep
if CRONO:                                  # year-by-year flows; 'effective' annual values levelize them with a_k
    yb = lambda v_: np.bincount(yidx, weights=v_, minlength=Y)
    Es_k = er * yb(lamX * Ps); Eb_k = er * yb((lam + psi) * Pb); Eb0_k = er * yb((lam + psi) * load)
    EXC_k = np.zeros(Y)
    if EXC:
        for p, hrs in groups:
            EXC_k[yidx[hrs[0]]] += 2 * TEP[p] * np.linalg.norm(Xs[hrs])
    CF_k = Es_k + (Eb0_k + CP0) - (CP + Eb_k + EXC_k + OaM)
    lev = lambda v_: crfe * float(np.sum(a_k * v_))                  # constant annual value with the same PV
    Es, Eb, EXC_COST, Eb0 = lev(Es_k), lev(Eb_k), lev(EXC_k), lev(Eb0_k)
    OPEX = CP + Eb + EXC_COST + OaM; OPEX0 = Eb0 + CP0; CF = Es + OPEX0 - OPEX
    NPV = float(np.sum(a_k * CF_k)) - Io - Irep
Wl, Wb, Ws = load.sum() / Y, Pb.sum() / Y, Ps.sum() / Y
Wc, Wd, wpv, wpvmx = Pc.sum() / Y, Pd.sum() / Y, Ppv.sum() / Y, Ppvmx.sum() / Y
LCOE = 1000 * (Io + Irep + OaM / crfe) / (Wl / crf)
G = 1000 * crf * (Eb + CP + EXC_COST) / (crfe * Wl)
Sv = 1000 * crf * Es / (crfe * Wl)
LCOEs = LCOE + G - Sv
LCOE0 = 1000 * OPEX0 * crf / (crfe * Wl)
# IRR and payback only without degradation (constant escalated cash flow); with degradation use validar_degradacion.py
if CRONO:
    flows = [-Io] + [CF_k[k] * (1 + e) ** k for k in range(n)]
    if USE_REPL and Crep > 0:
        life2 = (1 - EOL) / D_B; salvage = max(0.0, 1 - (n - R_Y) / life2); unit = RHO * Sc * CAPEX_BESS
        flows[R_Y] -= unit * Crep * (1 + e) ** R_Y; flows[n] += salvage * unit * Crep * (1 + e) ** n
    IRR = npf.irr(flows) * 100
    disc = np.cumsum([flows[k + 1] / (1 + i) ** (k + 1) for k in range(n)])
    kk = int(np.argmax(disc >= Io)) if disc[-1] >= Io else None
    PBT = (kk + (Io - (disc[kk - 1] if kk else 0)) / (disc[kk] - (disc[kk - 1] if kk else 0))) if kk is not None else float('nan')
elif DEG == 'none' and not EXPOST:
    flows = [-Io] + [CF * (1 + e) ** k for k in range(n)]
    IRR = npf.irr(flows) * 100
    disc = np.cumsum([CF * (1 + e) ** k / (1 + i) ** (k + 1) for k in range(n)])
    kk = int(np.argmax(disc >= Io)) if disc[-1] >= Io else None
    PBT = (kk + (Io - (disc[kk - 1] if kk else 0)) / (disc[kk] - (disc[kk - 1] if kk else 0))) if kk is not None else float('nan')
else:
    IRR = PBT = float('nan')
peak = per <= 5
cyc = Wd / eff_d / (DoD * C) if C > 0 else 0.0
summary = [
    ("Tag", tag, "-"), ("Conjunto", CONJUNTO, "-"), ("Years", Y, "-"), ("First year", YEARS[0], "-"),
    ("Solver", SOLVER, "-"), ("Status", status, "-"), ("Solve time", T_SOLVE, "s"), ("MIP gap", gap, "-"),
    ("Best bound", bound, "USD"), ("Nodes", nodes, "-"), ("Columns", ncol, "-"), ("Rows", nrow, "-"),
    ("Binaries", nbin, "-"), ("Norm constraints", len(groups), "-"),
    ("Cyclic SOC", CICLICO, "-"), ("Excess-power term", EXC_MODE or "hard cap", "-"), ("Optimized contracting", not SIN_CONTR, "-"),
    ("Fixed design from", FIJAR or "", "-"), ("Degradation", DEG, "-"), ("Replacement option", REPL, "-"),
    ("d_pv", D_PV, "1/yr"), ("d_b", D_B, "1/yr"), ("N_cyc", N_CYC, "-"), ("EOL", EOL, "-"), ("rho", RHO, "-"),
    ("CAPEX_BESS unit", CAPEX_BESS, "USD/kWh"), ("Discount rate i", i, "-"),
    ("f_pv", float(np.mean(f_pv)), "-"), ("f_bess (no replacement)", float(np.mean(f_b0)), "-"), ("f_bess (replacement)", float(np.mean(f_b1)), "-"),
    ("Chronological", CRONO, "-"),
    ("BESS capacity C", C, "kWh"), ("BESS inverter", Pinv, "kW"), ("PV capacity", Ppvinst, "kWp"), ("PV inverter", PinvPV, "kW"),
    ("Battery replaced (z)", z, "-"), ("Replaced capacity", Crep, "kWh"),
] + [(f"Contracted capacity P{p}", Pbmax[p], "kW") for p in range(1, 7)] + [
    ("Load energy Wl", Wl, "kWh/yr"), ("Energy bought Wb", Wb, "kWh/yr"), ("Energy sold Ws", Ws, "kWh/yr"),
    ("Energy bought in P1-P5", Pb[peak].sum() / Y, "kWh/yr"), ("Max purchase in P1-P5", Pb[peak].max(initial=0.0), "kW"),
    ("Excess energy above contract", Xs.sum() / Y, "kWh/yr"), ("Hours with excess", float((Xs > 1e-3).sum()) / Y, "h/yr"),
    ("Max excess", Xs.max(), "kW"), ("Excess-power charges", EXC_COST, "USD/yr"),
    ("BESS charged Wc", Wc, "kWh/yr"), ("BESS discharged Wd", Wd, "kWh/yr"), ("Equivalent cycles per year", cyc, "-"),
    ("PV generated wpvmx", wpvmx, "kWh/yr"), ("PV used wpv", wpv, "kWh/yr"), ("PV clipping+curtailment", wpvmx - wpv, "kWh/yr"),
    ("Initial SOC", SOC0, "kWh"), ("Final SOC", SOC[-1], "kWh"),
    ("CAPEX I0", Io, "USD"), ("Battery replacement net PV", Irep, "USD"), ("O&M of assets", OaM, "USD/yr"),
    ("Energy purchases Eb", Eb, "USD/yr"), ("Energy sales Es", Es, "USD/yr"), ("Capacity charges CP", CP, "USD/yr"),
    ("Spot value of purchases Xb", er * float(np.sum(lam * Pb)) / Y, "USD/yr"), ("Spot value of load X0", er * float(np.sum(lam * load)) / Y, "USD/yr"),
    ("Purchases without project Eb0", Eb0, "USD/yr"), ("Capacity charges without project CP0", CP0, "USD/yr"),
    ("OPEX", OPEX, "USD/yr"), ("OPEX0", OPEX0, "USD/yr"), ("Savings OPEX0-OPEX", OPEX0 - OPEX, "USD/yr"),
    ("Cash flow CF", CF, "USD/yr"), ("NPV", NPV, "USD"), ("IRR", IRR, "%"), ("Discounted payback", PBT, "yr"),
    ("Asset LCOE (Wl)", LCOE, "USD/MWh"), ("Grid payments G", G, "USD/MWh"), ("Export revenue S", Sv, "USD/MWh"),
    ("Supply LCOE LCOE_s (Wl)", LCOEs, "USD/MWh"), ("Grid-only LCOE 0 (Wl)", LCOE0, "USD/MWh"),
    ("V = LCOE0 - LCOE_s", LCOE0 - LCOEs, "USD/MWh"), ("NPV*crf/Wl (check = V)", 1000 * NPV * crf / Wl, "USD/MWh"),
    ("crf", crf, "-"), ("crfe", crfe, "-"),
    ("Capacity tariff scale", KPOT, "-"), ("Spot level scale", PNIV, "-"), ("Spot daily-spread scale", PDIF, "-"),
    ("Risk objective", RIESGO or "expected NPV", "-"),
]
if NPVY_ROWS is not None:
    _npvy = np.array([float(cv @ x[ci]) + off_y for ci, cv, off_y in NPVY_ROWS])
    _srt = np.sort(_npvy)
    summary += [(f"NPV if year {YEARS[y]} repeated", _npvy[y], "USD") for y in range(Y)]
    summary += [("Mean of NPV_y (check = NPV)", _npvy.mean(), "USD"), ("Worst NPV_y", _srt[0], "USD")]
    for _b in (0.8, 0.9):
        _m = max(1, int(round((1 - _b) * Y)))
        summary.append((f"CVaR{_b:g} of NPV_y (mean of worst {_m})", _srt[:_m].mean(), "USD"))
    if RIESGO == 'regret':
        summary.append(("Max regret", float(np.max(np.array(NPVopt) - _npvy)), "USD"))
with open(f'results_summary_{tag}.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(["Variable", "Value", "Unit"]); w.writerows(summary)
with open(f'results_by_year_{tag}.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(["Year", "PV generated kWh", "Bought kWh", "Sold kWh", "Bought in P1-P5 kWh", "Excess kWh",
                "Excess charges USD", "Mean spot EUR2024/MWh", "Eb USD", "Es USD", "Cash flow USD", "LCOE_s USD/MWh", "LCOE0 USD/MWh", "Xb USD", "X0 USD", "CP USD", "Eb0 USD"])
    for k in range(Y):
        s = slice(k * 8760, min(N, (k + 1) * 8760))
        eb = er * np.sum((lam[s] + psi[s]) * Pb[s]); es = er * np.sum(lamX[s] * Ps[s])
        eb0 = er * np.sum((lam[s] + psi[s]) * load[s])
        ex = sum(2 * TEP[p] * np.linalg.norm(Xs[hrs]) for p, hrs in groups if hrs[0] // 8760 == k) if EXC else 0.0
        cf = es + eb0 + CP0 - (CP + eb + ex + OaM)
        Wk = load[s].sum()
        w.writerow([YEARS[k], Ppvmx[s].sum(), Pb[s].sum(), Ps[s].sum(), Pb[s][peak[s]].sum(), Xs[s].sum(), ex,
                    1000 * lam[s].mean(), eb, es, cf, LCOE + 1000 * crf * (eb + CP + ex) / (crfe * Wk) - 1000 * crf * es / (crfe * Wk),
                    1000 * (eb0 + CP0) * crf / (crfe * Wk), er * np.sum(lam[s] * Pb[s]), er * np.sum(lam[s] * load[s]), CP, eb0])
if HORARIO:
    with gzip.open(f'solution_{tag}.csv.gz', 'wt', encoding='utf-8') as f:
        f.write("Hour,Periodo,Pb,Ppv,Pd,Ppvmax,Ps,Pc,SOC,Excess,SpotPrice\n")
        for k in range(N):
            f.write(f"{k + 1},{per[k]},{Pb[k]:.4f},{Ppv[k]:.4f},{Pd[k]:.4f},{Ppvmx[k]:.4f},{Ps[k]:.4f},{Pc[k]:.4f},{SOC[k]:.4f},{Xs[k]:.4f},{lam[k]}\n")
for name, val, unit in summary:
    print(f"  {name:38s} {val:>16,.2f} {unit}" if isinstance(val, (float, np.floating)) else f"  {name:38s} {val!s:>16} {unit}")
print(f"Written results_summary_{tag}.csv")
