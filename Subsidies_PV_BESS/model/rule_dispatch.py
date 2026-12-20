#!/usr/bin/env python3
"""
rule_dispatch.py - Contract price floor under a rule-based (non-optimized) dispatch.

Same data and parameters as sizing_model.py (2024 Spanish spot prices, 6.1TD tariff, Madrid PV
profile, 1 MW data center). The design is either read from a results file of sizing_model.py or
searched on a grid. The dispatch follows a price-blind self-consumption rule:

  1. PV serves the load first.
  2. PV surplus charges the battery; the rest is exported (up to the connection capacity) or curtailed.
  3. A deficit is covered by the battery and then by grid purchases.
  4. The battery is never charged from the grid and never discharges to the grid (no arbitrage).

The contracted capacity of each tariff block is set ex post to the smallest value compatible with the
resulting purchases (monotone in the block index, block 6 equal to the connection capacity), as the
MILP does. Costs, NPV and levelized quantities use the same formulas as sizing_model.py.

Usage (from model/):
    python rule_dispatch.py                     # optimal design of sizing_model.py with the rule
    python rule_dispatch.py --grid              # best design under the rule (grid search)
Writes ../data/model_outputs/results_rule_<case>.csv
"""
import argparse, csv, os, re
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
INP = os.path.join(AQUI, '..', 'data', 'inputs')
OUT = os.path.join(AQUI, '..', 'data', 'model_outputs')


def read_inc(name):
    v = {}
    for line in open(os.path.join(INP, name), encoding='utf-8'):
        if line.lstrip().startswith('t'):
            p = re.split(r'\s+', line.strip())
            v[int(p[0][1:])] = float(p[1])
    return np.array([v.get(t, 0.0) for t in range(1, 8761)])


# ---- data and parameters: identical to sizing_model.py ----
lam = read_inc('lambda_spain_localtime.inc'); psi = read_inc('psi.inc')
Plu = read_inc('PluDataCenter.inc'); Ppvu = read_inc('PpvuMadridSarah20052023_localtime.inc')
per = read_inc('periodo.inc').astype(int); per[per == 0] = 6
Plinst = 1000.0; PmaxF = Plinst
eff_c = eff_d = 0.9624; DoD = 0.90; er = 1.1; Sc = 1.2
OaMpv, OaMbess = 12.5, 5.9
CAPEX_pv, CAPEX_BESS, CAPEX_inverter = 388, 185, 48
i, n, e = 7.7 / 100, 20, 2.5 / 100
ir = (i - e) / (1 + e)
crf = (i * (i + 1) ** n) / ((i + 1) ** n - 1)
crfe = (1 + e) * (ir * (ir + 1) ** n) / ((ir + 1) ** n - 1)
kappa = np.array([0, 28.79187, 15.07764, 6.55917, 5.17209, 1.93281, 0.91609]) * er
load = Plinst * Plu
Wl = load.sum()
OPEX0 = er * ((lam + psi) * load).sum() + kappa[1:].sum() * PmaxF


def simulate(Ppv_inst, C, Pinv):
    """Hourly self-consumption rule. Returns purchases, sales, PV used, charge, discharge (kW)."""
    smin, smax = (1 - DoD) / 2 * C, ((1 - DoD) / 2 + DoD) * C
    soc = smin
    Pb = np.zeros(8760); Ps = np.zeros(8760); Pc = np.zeros(8760); Pd = np.zeros(8760); Pu = np.zeros(8760)
    pv = Ppv_inst * Ppvu
    for t in range(8760):
        net = pv[t] - load[t]
        if net >= 0:
            c = min(net, Pinv, (smax - soc) / eff_c) if C > 0 else 0.0
            soc += c * eff_c; Pc[t] = c
            s = min(net - c, PmaxF); Ps[t] = s
            Pu[t] = load[t] + c + s
        else:
            d = min(-net, Pinv, (soc - smin) * eff_d) if C > 0 else 0.0
            soc -= d / eff_d; Pd[t] = d
            Pb[t] = -net - d; Pu[t] = pv[t]
    return Pb, Ps, Pu, Pc, Pd


def evaluate(Ppv_inst, C, Pinv, name='rule'):
    Pb, Ps, Pu, Pc, Pd = simulate(Ppv_inst, C, Pinv)
    # smallest contracted capacity per block, monotone (Pbmax[p+1] >= Pbmax[p]), block 6 >= connection capacity
    pmax = np.array([0.0] + [max(Pb[per == p].max() if (per == p).any() else 0.0, 0.0) for p in range(1, 7)])
    for p in range(2, 7):
        pmax[p] = max(pmax[p], pmax[p - 1])
    pmax[6] = max(pmax[6], PmaxF)
    PinvPV = Plinst + PmaxF + Pinv
    Io = Sc * (CAPEX_pv * Ppv_inst + CAPEX_BESS * C + CAPEX_inverter * (Pinv + PinvPV))
    Es = er * (lam * Ps).sum()
    Eb = er * ((lam + psi) * Pb).sum()
    CP = (kappa[1:] * pmax[1:]).sum()
    OM = OaMpv * Ppv_inst + OaMbess * C
    OPEX = CP + Eb + OM
    CF = Es + OPEX0 - OPEX
    NPV = CF / crfe - Io
    asset = 1000 * (Io + OM / crfe) / (Wl / crf)
    G = 1000 * crf * (Eb + CP) / (crfe * Wl)
    S = 1000 * crf * Es / (crfe * Wl)
    LS = asset + G - S
    L0 = 1000 * OPEX0 * crf / (crfe * Wl)
    return dict(case=name, PV_kWp=Ppv_inst, BESS_kWh=C, BESS_inv_kW=Pinv, Wb=Pb.sum(), Ws=Ps.sum(),
                Wc=Pc.sum(), Wd=Pd.sum(), curtail=(Ppv_inst * Ppvu).sum() - Pu.sum(),
                CAPEX=Io, Eb=Eb, Es=Es, CP=CP, NPV=NPV, asset_LCOE=asset, G=G, S=S, LCOE_s=LS,
                LCOE_0=L0, V=L0 - LS, **{f'Pbmax{p}': pmax[p] for p in range(1, 7)})


def design_from(case):
    d = {r[0]: float(r[1]) for r in csv.reader(open(os.path.join(OUT, f'results_summary_{case}.csv')))
         if r[0] not in ('Variable', 'Case')}
    return d['PV capacity'], d['BESS capacity C'], d['BESS inverter']


def write(rows, fname):
    with open(os.path.join(OUT, fname), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--grid', action='store_true', help='grid search of the best design under the rule')
    a = ap.parse_args()
    if not a.grid:
        r = evaluate(*design_from('optimal'), name='optimal design, rule dispatch')
        write([r], 'results_rule_optimal.csv')
    else:
        rows = []
        for pv in np.arange(0, 10001, 250):
            for c in np.arange(0, 20001, 500):
                for h in (0.5, 1, 1.5, 2, 3, 4, 6):  # battery duration (h): inverter = C / h
                    if c == 0 and h != 1:
                        continue
                    rows.append(evaluate(pv, c, c / h if c > 0 else 0.0, name='grid'))
        best = max(rows, key=lambda r: r['NPV'])
        best['case'] = 'best design under the rule'
        write(rows, 'results_rule_grid.csv'); write([best], 'results_rule_best.csv')
        r = best
    for k in ('case', 'PV_kWp', 'BESS_kWh', 'BESS_inv_kW', 'Wb', 'Ws', 'curtail', 'CAPEX', 'NPV',
              'asset_LCOE', 'G', 'S', 'LCOE_s', 'LCOE_0', 'V', 'CP'):
        print(f'{k:>12}: {r[k]:,.2f}' if not isinstance(r[k], str) else f'{k:>12}: {r[k]}')
