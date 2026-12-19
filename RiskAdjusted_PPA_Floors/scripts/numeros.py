# All numbers of the Energy Economics paper, from the result files in this folder.
# Usage: python scripts/numeros.py   (reads results/, writes results/numeros.json and results/npv_samples.json)
import sys, os, csv, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.chdir(os.path.join(HERE, '..', 'results'))
import bootstrap_contratos as bt
n = 20
def summ(f): return {r['Variable']: r['Value'] for r in csv.DictReader(open(f))}
def g(d, k): return float(d[k])
def paths(Y, B, L, rng):
    if L == 1: return rng.integers(0, Y, size=(B, n))
    nb = -(-n // L); st = rng.integers(0, Y, size=(B, nb)); idx = (st[:, :, None] + np.arange(L)[None, None, :]) % Y
    return idx.reshape(B, -1)[:, :n]
def sims(tag, L=3, B=40000, seed=5, tyndp=None, p=0.0):
    s = summ(f'results_summary_{tag}.csv'); Io = g(s, 'CAPEX I0') + g(s, 'Battery replacement net PV')
    years, M = bt.load_eval(tag); rng = np.random.default_rng(seed); idx = paths(len(years), B, L, rng); K = np.arange(n)
    pv = lambda c: (M[c][idx, K] * bt.disc).sum(1); lev = lambda x: bt.crf * x / bt.Wl
    o = dict(NPV=(pv('CF') - Io) / 1e6, LCOE=lev(Io + pv('OaM')), G=lev(pv('Eb') + pv('CP') + pv('EXC')), S=lev(pv('Es')),
             L0=lev(pv('Eb0') + pv('CP0')), Xb=lev(pv('Xb')))
    if tyndp:
        d = summ(tyndp); m = rng.random(B) < p
        o['G'][m] = g(d, 'Grid payments G'); o['S'][m] = g(d, 'Export revenue S'); o['L0'][m] = g(d, 'Grid-only LCOE 0 (Wl)')
        o['NPV'][m] = g(d, 'NPV') / 1e6
    o['LCs'] = o['LCOE'] + o['G'] - o['S']; o['V'] = o['L0'] - o['LCs']
    o['npvy'] = ((M['CF'] * bt.disc).sum(1) - Io) / 1e6; o['years'] = years; o['M'] = M; o['Io'] = Io
    return o
def rho(x, lam, a=0.95):
    t = np.quantile(x, a); return x.mean() + lam * (x[x >= t].mean() - x.mean())
def cvar_low(x, a=5):
    t = np.percentile(x, a); return x[x <= t].mean()
T = lambda tag: f'results_summary_futuro_tyndp_excl1_deg_crono_fx-{tag}_ee185_gurobi.csv'
D = [('17years_excl1_deg_gurobi', 'Expected NPV'), ('17years_excl1_deg_cvar0.8-0.5_gurobi', 'CVaR, $\\beta=0.8$, $\\lambda=0.5$'),
     ('17years_excl1_deg_cvar0.8-1_gurobi', 'CVaR, $\\beta=0.8$, $\\lambda=1$'), ('17years_excl1_deg_cvar0.9-1_gurobi', 'CVaR, $\\beta=0.9$, $\\lambda=1$'),
     ('17years_excl1_deg_regret_gurobi', 'Minimax regret'), ('publicado_excl1_deg_gurobi', 'Synthetic year'),
     ('y2007_2015_excl1_deg_gurobi', 'Designed in 2015'), ('y2020_excl1_deg_gurobi', 'Optimum of 2020'), ('y2022_excl1_deg_gurobi', 'Optimum of 2022')]
R = {}
# per-year optima
R['years'] = []
for y in range(2007, 2024):
    d = summ(f'results_summary_y{y}_excl1_deg_gurobi.csv')
    R['years'].append(dict(year=y, NPV=g(d, 'NPV') / 1e6, PV=g(d, 'PV capacity'), C=g(d, 'BESS capacity C'), P1=g(d, 'Contracted capacity P1'),
                           LCOE=g(d, 'Asset LCOE (Wl)'), G=g(d, 'Grid payments G'), S=g(d, 'Export revenue S'), LCs=g(d, 'Supply LCOE LCOE_s (Wl)'),
                           L0=g(d, 'Grid-only LCOE 0 (Wl)'), spot=g(d, 'Spot value of load X0') / 8760))
# divergence sweep
R['sweep'] = []
for t, lab in [('', 'Base'), ('cbess120_', 'Battery 120'), ('cbess150_', 'Battery 150'), ('cbess250_', 'Battery 250'),
               ('kp0.5_', 'Capacity tariffs x0.5'), ('kp1.5_', 'Capacity tariffs x1.5'), ('pl0.75_', 'Spot level x0.75'),
               ('pl1.25_', 'Spot level x1.25'), ('pd0.5_', 'Daily spread x0.5'), ('pd1.5_', 'Daily spread x1.5')]:
    d = summ(f'results_summary_17years_excl1_deg_{t}gurobi.csv')
    R['sweep'].append(dict(case=lab, NPV=g(d, 'NPV') / 1e6, PV=g(d, 'PV capacity'), C=g(d, 'BESS capacity C'), P1=g(d, 'Contracted capacity P1'),
                           LCOE=g(d, 'Asset LCOE (Wl)'), G=g(d, 'Grid payments G'), S=g(d, 'Export revenue S'), LCs=g(d, 'Supply LCOE LCOE_s (Wl)'), L0=g(d, 'Grid-only LCOE 0 (Wl)')))
# designs: bootstrap, periods, TYNDP
R['designs'] = []
P1_, P2_ = list(range(2007, 2016)), list(range(2016, 2024)); P3_ = [y for y in P2_ if y not in (2021, 2022)]
for tag, lab in D:
    d = summ(f'results_summary_{tag}.csv'); o = sims(tag)
    per = lambda yrs: float(((o['M']['CF'][[o['years'].index(y) for y in yrs]].mean(0) * bt.disc).sum() - o['Io']) / 1e6)
    rec = dict(tag=tag, label=lab, PV=g(d, 'PV capacity'), C=g(d, 'BESS capacity C'), Pinv=g(d, 'BESS inverter'), P1=g(d, 'Contracted capacity P1'), P2=g(d, 'Contracted capacity P2'),
               NPVmean=float(o['NPV'].mean()), NPVsd=float(o['NPV'].std()), NPVp5=float(np.percentile(o['NPV'], 5)), NPVcvar5=float(cvar_low(o['NPV'])),
               Pneg=float(np.mean(o['NPV'] < 0)), LCOE=float(o['LCOE'].mean()), LCs=float(o['LCs'].mean()), LCsd=float(o['LCs'].std()),
               V=float(o['V'].mean()), Vsd=float(o['V'].std()), sdGS=float(np.std(o['G'] - o['S'])), sdG=float(o['G'].std()), sdS=float(o['S'].std()),
               sdL0=float(o['L0'].std()), corrXbS=float(np.corrcoef(o['Xb'], o['S'])[0, 1]),
               worst=float(o['npvy'].min()), worst_year=int(o['years'][int(o['npvy'].argmin())]),
               p0715=per(P1_), p1623=per(P2_), p1623x=per(P3_), p17=per(P1_ + P2_))
    try:
        t = summ(T(tag)); rec.update(TY_NPV=g(t, 'NPV') / 1e6, TY_IRR=g(t, 'IRR'), TY_G=g(t, 'Grid payments G'), TY_S=g(t, 'Export revenue S'),
                                     TY_LCs=g(t, 'Supply LCOE LCOE_s (Wl)'), TY_L0=g(t, 'Grid-only LCOE 0 (Wl)'))
    except FileNotFoundError:
        pass
    R['designs'].append(rec)
d = summ('results_summary_futuro_tyndp_excl1_deg_crono_ee185_gurobi.csv')
R['tyndp_opt'] = dict(NPV=g(d, 'NPV') / 1e6, PV=g(d, 'PV capacity'), C=g(d, 'BESS capacity C'), IRR=g(d, 'IRR'), LCs=g(d, 'Supply LCOE LCOE_s (Wl)'), L0=g(d, 'Grid-only LCOE 0 (Wl)'))
d16 = summ('results_summary_y2016_2023_excl1_deg_gurobi.csv')
R['hindsight1623'] = dict(PV=g(d16, 'PV capacity'), C=g(d16, 'BESS capacity C'), P1=g(d16, 'Contracted capacity P1'), p1623=None)
o = sims('y2016_2023_excl1_deg_gurobi')
per = lambda yrs: float(((o['M']['CF'][[o['years'].index(y) for y in yrs]].mean(0) * bt.disc).sum() - o['Io']) / 1e6)
R['hindsight1623'].update(p0715=per(P1_), p1623=per(P2_), p1623x=per(P3_), p17=per(P1_ + P2_))
# block length sensitivity, central design
R['blocks'] = []
for L in (1, 3, 5):
    o = sims('17years_excl1_deg_gurobi', L=L)
    R['blocks'].append(dict(L=L, NPVsd=float(o['NPV'].std()), p5=float(np.percentile(o['NPV'], 5)), sdGS=float(np.std(o['G'] - o['S'])), sdL0=float(o['L0'].std())))
# risk-adjusted floors and ceilings
R['floors'] = []
for tag, lab in D[:2]:
    for p in (0.0, 0.1, 0.25):
        o = sims(tag, tyndp=T(tag), p=p)
        for lam in (0.0, 0.5, 1.0):
            fl = {'A': rho(o['LCs'], lam), 'B': rho(o['LCOE'] - o['S'], lam), 'C': rho(o['LCOE'], lam)}
            ce = {'A': rho(o['L0'], lam), 'B': rho(o['L0'], lam) - rho(o['G'], lam), 'C': rho(o['L0'], lam) - rho(o['G'] - o['S'], lam)}
            R['floors'].append(dict(design=lab, p=p, lam=lam, **{f'floor{k}': fl[k] for k in 'ABC'}, **{f'ceil{k}': ce[k] for k in 'ABC'}))
# floors on a fine lambda grid for the figure (central design)
R['floorgrid'] = []
for p in (0.0, 0.25):
    o = sims('17years_excl1_deg_gurobi', tyndp=T('17years_excl1_deg_gurobi'), p=p)
    for lam in np.linspace(0, 1, 11):
        R['floorgrid'].append(dict(p=p, lam=float(lam), floorA=rho(o['LCs'], lam), floorB=rho(o['LCOE'] - o['S'], lam), floorC=rho(o['LCOE'], lam),
                                   ceilA=rho(o['L0'], lam), ceilB=rho(o['L0'], lam) - rho(o['G'], lam), ceilC=rho(o['L0'], lam) - rho(o['G'] - o['S'], lam)))
# bootstrap NPV samples for the distribution figure
o = {tag: sims(tag)['NPV'][:20000].tolist() for tag in ['17years_excl1_deg_gurobi', '17years_excl1_deg_cvar0.8-0.5_gurobi', 'publicado_excl1_deg_gurobi', '17years_excl1_deg_regret_gurobi']}
json.dump(o, open('npv_samples.json', 'w'))
# central-design contract TYNDP margins with historical prices (alpha = 0.5)
oc = sims('17years_excl1_deg_gurobi'); Gm, Sm, LCm, L0m = oc['G'].mean(), oc['S'].mean(), oc['LCOE'].mean(), oc['L0'].mean(); Vm = L0m - (LCm + Gm - Sm)
t = summ(T('17years_excl1_deg_gurobi')); G2, S2, L02 = g(t, 'Grid payments G'), g(t, 'Export revenue S'), g(t, 'Grid-only LCOE 0 (Wl)')
fl = {'A': LCm + Gm - Sm, 'B': LCm - Sm, 'C': LCm}; R['tyndp_contracts'] = []
for k in 'ABC':
    pi = fl[k] + 0.5 * Vm
    dev = {'A': pi - (LCm + G2 - S2), 'B': pi - (LCm - S2), 'C': pi - LCm}[k]; pc = {'A': pi, 'B': pi + G2, 'C': pi + G2 - S2}[k]
    R['tyndp_contracts'].append(dict(k=k, price=pi, dev=dev, pros_saving=L02 - pc, dev_hist=0.5 * Vm, pros_hist=0.5 * Vm))
json.dump(R, open('numeros.json', 'w'), indent=1)
print(json.dumps({k: R[k] for k in ['tyndp_opt', 'hindsight1623', 'blocks', 'tyndp_contracts']}, indent=1))
for r in R['designs']: print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k not in ('tag',)})
