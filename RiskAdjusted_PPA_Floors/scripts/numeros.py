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
def sims(tag, L=3, B=40000, seed=5, tyndp=None, p=0.0, i_rate=None, excl=()):
    s = summ(f'results_summary_{tag}.csv'); Io = g(s, 'CAPEX I0') + g(s, 'Battery replacement net PV')
    years, M = bt.load_eval(tag)
    if excl:
        keep = [j for j, y in enumerate(years) if int(y) not in excl]; years = [years[j] for j in keep]; M = {c: M[c][keep] for c in M}
    rng = np.random.default_rng(seed); idx = paths(len(years), B, L, rng); K = np.arange(n)
    if i_rate is None:
        disc, crf = bt.disc, bt.crf
    else:
        disc = (1 + 0.025) ** np.arange(n) / (1 + i_rate) ** np.arange(1, n + 1); crf = i_rate * (1 + i_rate) ** n / ((1 + i_rate) ** n - 1)
    pv = lambda c: (M[c][idx, K] * disc).sum(1); lev = lambda x: crf * x / bt.Wl
    o = dict(NPV=(pv('CF') - Io) / 1e6, LCOE=lev(Io + pv('OaM')), G=lev(pv('Eb') + pv('CP') + pv('EXC')), S=lev(pv('Es')),
             L0=lev(pv('Eb0') + pv('CP0')), Xb=lev(pv('Xb')))
    if tyndp:
        d = summ(tyndp); m = rng.random(B) < p
        o['G'][m] = g(d, 'Grid payments G'); o['S'][m] = g(d, 'Export revenue S'); o['L0'][m] = g(d, 'Grid-only LCOE 0 (Wl)')
        o['NPV'][m] = g(d, 'NPV') / 1e6
    o['LCs'] = o['LCOE'] + o['G'] - o['S']; o['V'] = o['L0'] - o['LCs']
    o['npvy'] = ((M['CF'] * disc).sum(1) - Io) / 1e6; o['years'] = years; o['M'] = M; o['Io'] = Io
    return o
def rho(x, lam, a=0.95):
    t = np.quantile(x, a); return x.mean() + lam * (x[x >= t].mean() - x.mean())
def cvar_low(x, a=5):
    t = np.percentile(x, a); return x[x <= t].mean()
T = lambda tag: f'results_summary_futuro_tyndp_excl1_deg_crono_fx-{tag}_ee185_gurobi.csv'
D = [('17years_excl1_deg_gurobi', 'Expected NPV'),
     ('17years_excl1_deg_cvar0.8-0.5_gurobi', 'Owner CVaR, $\\lambda=0.5$'),
     ('17years_excl1_deg_cvar0.8-0.99_gurobi', 'Owner CVaR, $\\lambda=0.99$'),
     ('17years_excl1_deg_cvar0.9-0.99_gurobi', 'Owner CVaR, $\\beta=0.9$, $\\lambda=0.99$'),
     ('17years_excl1_deg_cvar0.8-0.5dev_gurobi', 'Developer CVaR, $\\lambda=0.5$'),
     ('17years_excl1_deg_cvar0.8-0.99dev_gurobi', 'Developer CVaR, $\\lambda=0.99$'),
     ('17years_excl1_deg_regret_gurobi', 'Minimax regret'), ('publicado_excl1_deg_gurobi', 'Synthetic year'),
     ('y2007_2015_excl1_deg_gurobi', 'Designed in 2015'), ('y2020_excl1_deg_gurobi', 'Optimum of 2020'), ('y2022_excl1_deg_gurobi', 'Optimum of 2022'),
     ('17years_excl1_deg_tx0.07-0_gurobi', 'Expected NPV, 7\\,\\% export tax')]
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
               ('pl1.25_', 'Spot level x1.25'), ('pd0.5_', 'Daily spread x0.5'), ('pd1.5_', 'Daily spread x1.5'),
               ('pl0.75_cbess120_', 'Battery 120, spot x0.75'), ('pl1.25_cbess120_', 'Battery 120, spot x1.25'),
               ('pl0.75_cbess250_', 'Battery 250, spot x0.75'), ('pl1.25_cbess250_', 'Battery 250, spot x1.25')]:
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
        for lam in ((0.0, 0.5, 1.0) if p == 0 else (0.0,)):   # with p > 0 only risk-neutral expectations (TYNDP is not mixed into the CVaR)
            fl = {'A': rho(o['LCs'], lam), 'B': rho(o['LCOE'] - o['S'], lam), 'C': rho(o['LCOE'], lam)}
            ce = {'A': rho(o['L0'], lam), 'B': rho(o['L0'], lam) - rho(o['G'], lam), 'C': rho(o['L0'], lam) - rho(o['G'] - o['S'], lam)}
            R['floors'].append(dict(design=lab, p=p, lam=lam, **{f'floor{k}': fl[k] for k in 'ABC'}, **{f'ceil{k}': ce[k] for k in 'ABC'}))
# floors on a fine lambda grid for the figure (central design)
R['floorgrid'] = []
for p in (0.0,):
    o = sims('17years_excl1_deg_gurobi', tyndp=T('17years_excl1_deg_gurobi'), p=p)
    for lam in np.linspace(0, 1, 11):
        R['floorgrid'].append(dict(p=p, lam=float(lam), floorA=rho(o['LCs'], lam), floorB=rho(o['LCOE'] - o['S'], lam), floorC=rho(o['LCOE'], lam),
                                   ceilA=rho(o['L0'], lam), ceilB=rho(o['L0'], lam) - rho(o['G'], lam), ceilC=rho(o['L0'], lam) - rho(o['G'] - o['S'], lam)))
# bootstrap NPV samples for the distribution figure
o = {tag: sims(tag)['NPV'][:20000].tolist() for tag in ['17years_excl1_deg_gurobi', '17years_excl1_deg_cvar0.8-0.5_gurobi', '17years_excl1_deg_cvar0.8-0.5dev_gurobi', 'publicado_excl1_deg_gurobi', '17years_excl1_deg_regret_gurobi']}
json.dump(o, open('npv_samples.json', 'w'))
# central-design contract TYNDP margins with historical prices (alpha = 0.5)
oc = sims('17years_excl1_deg_gurobi'); Gm, Sm, LCm, L0m = oc['G'].mean(), oc['S'].mean(), oc['LCOE'].mean(), oc['L0'].mean(); Vm = L0m - (LCm + Gm - Sm)
t = summ(T('17years_excl1_deg_gurobi')); G2, S2, L02 = g(t, 'Grid payments G'), g(t, 'Export revenue S'), g(t, 'Grid-only LCOE 0 (Wl)')
fl = {'A': LCm + Gm - Sm, 'B': LCm - Sm, 'C': LCm}; R['tyndp_contracts'] = []
for k in 'ABC':
    pi = fl[k] + 0.5 * Vm
    dev = {'A': pi - (LCm + G2 - S2), 'B': pi - (LCm - S2), 'C': pi - LCm}[k]; pc = {'A': pi, 'B': pi + G2, 'C': pi + G2 - S2}[k]
    R['tyndp_contracts'].append(dict(k=k, price=pi, dev=dev, pros_saving=L02 - pc, dev_hist=0.5 * Vm, pros_hist=0.5 * Vm))
# --- rolling out-of-sample: design with 2007..a, evaluate on a+1..2023 ---
def per_npv(tag, yrs):
    o = sims(tag, B=10)
    return float(((o['M']['CF'][[o['years'].index(y) for y in yrs]].mean(0) * bt.disc).sum() - o['Io']) / 1e6)
R['oos'] = []
for a in (2011, 2013, 2015, 2017, 2019):
    ev = list(range(a + 1, 2024)); evx = [y for y in ev if y not in (2021, 2022)]
    tg = f'y2007_{a}_excl1_deg_gurobi'; d = summ(f'results_summary_{tg}.csv')
    R['oos'].append(dict(split=a, C=g(d, 'BESS capacity C'), PV=g(d, 'PV capacity'), P1=g(d, 'Contracted capacity P1'),
                         design_eval=per_npv(tg, ev), ref_eval=per_npv('17years_excl1_deg_gurobi', ev),
                         design_evx=per_npv(tg, evx), ref_evx=per_npv('17years_excl1_deg_gurobi', evx), n_eval=len(ev)))
# --- revision analyses ---
def prices(o, ld, lh):
    fl = {'A': rho(o['LCs'], ld), 'B': rho(o['LCOE'] - o['S'], ld), 'C': rho(o['LCOE'], ld)}
    ce = {'A': rho(o['L0'], lh), 'B': rho(o['L0'], lh) - rho(o['G'], lh), 'C': rho(o['L0'], lh) - rho(o['G'] - o['S'], lh)}
    return fl, ce
# heterogeneous preferences (history only, central design)
oc = sims('17years_excl1_deg_gurobi'); R['hetero'] = []
for ld in (0, 0.25, 0.5, 0.75, 1.0):
    for lh in (0, 0.25, 0.5, 0.75, 1.0):
        fl, ce = prices(oc, ld, lh); V = {k: ce[k] - fl[k] for k in 'ABC'}
        R['hetero'].append(dict(ld=ld, lh=lh, **{f'V{k}': V[k] for k in 'ABC'}, **{f'floor{k}': fl[k] for k in 'ABC'}, best=max(V, key=V.get)))
# block length: premium on the full-supply floor
R['blockprem'] = []
for L in (1, 3, 5, 10):
    o = sims('17years_excl1_deg_gurobi', L=L)
    R['blockprem'].append(dict(L=L, floorA0=rho(o['LCs'], 0), floorA1=rho(o['LCs'], 1), premA=rho(o['LCs'], 1) - rho(o['LCs'], 0),
                               premB=rho(o['LCOE'] - o['S'], 1) - rho(o['LCOE'] - o['S'], 0)))
# discount rate: floors at a lower rate (risk in the price, not in the discount rate)
R['disc'] = []
for ir in (0.04, 0.077):
    o = sims('17years_excl1_deg_gurobi', i_rate=ir)
    for lam in (0, 0.5, 1):
        fl, ce = prices(o, lam, lam); R['disc'].append(dict(i=ir, lam=lam, **{f'floor{k}': fl[k] for k in 'ABC'}, **{f'V{k}': ce[k] - fl[k] for k in 'ABC'}))
# regime stress test: prices if TYNDP materializes (deterministic), and expected prices with probability p (risk neutral)
R['stress'] = []
for tag, lab in D:
    try:
        t = summ(T(tag))
    except FileNotFoundError:
        continue
    o = sims(tag); LC = float(o['LCOE'].mean()); G2, S2, L02 = g(t, 'Grid payments G'), g(t, 'Export revenue S'), g(t, 'Grid-only LCOE 0 (Wl)')
    rec = dict(tag=tag, label=lab, hist_floorA=float(o['LCs'].mean()), hist_floorB=float((o['LCOE'] - o['S']).mean()),
               ty_floorA=LC + G2 - S2, ty_floorB=LC - S2, floorC=LC, ty_ceilA=L02, ty_ceilB=L02 - G2, ty_ceilC=L02 - G2 + S2,
               hist_ceilA=float(o['L0'].mean()), ty_V=L02 - (LC + G2 - S2))
    R['stress'].append(rec)
json.dump(R, open('numeros.json', 'w'), indent=1)
print(json.dumps({k: R[k] for k in ['tyndp_opt', 'hindsight1623', 'blocks', 'tyndp_contracts']}, indent=1))
for r in R['designs']: print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k not in ('tag',)})
# confidence level of the pricing CVaR: premium on the full-supply floor (lambda = 1)
R['alpha'] = [dict(a=a, prem=rho(oc['LCs'], 1.0, a) - oc['LCs'].mean()) for a in (0.90, 0.95, 0.99)]
# without the crisis years 2021-2022 (15-year record)
ox = sims('17years_excl1_deg_gurobi', excl=(2021, 2022))
R['nocrisis'] = dict(NPVmean=ox['NPV'].mean(), NPVsd=ox['NPV'].std(), LCs=ox['LCs'].mean(), L0=ox['L0'].mean(),
                     floorA1=rho(ox['LCs'], 1.0), prem1=rho(ox['LCs'], 1.0) - ox['LCs'].mean(), V=ox['V'].mean(),
                     **{f'V{k}1': v for k, v in ((k, prices(ox, 1.0, 1.0)[1][k] - prices(ox, 1.0, 1.0)[0][k]) for k in 'ABC')})
json.dump(R, open('numeros.json', 'w'), indent=1, default=float)

# risk-adjusted floors and ranges of every design (equal preferences)
R['design_floors'] = []
for tag, lab in D:
    o = oc if tag == '17years_excl1_deg_gurobi' else sims(tag)
    for lam in (0.0, 0.99):
        fl, ce = prices(o, lam, lam)
        R['design_floors'].append(dict(label=lab, lam=lam, **{f'floor{k}': fl[k] for k in 'ABC'}, **{f'V{k}': ce[k] - fl[k] for k in 'ABC'}))
# uncertainty of the premium on the full-supply floor: outer block bootstrap of the 17-year record
yrs, Mc = bt.load_eval('17years_excl1_deg_gurobi'); Yn = len(yrs); s0 = summ('results_summary_17years_excl1_deg_gurobi.csv')
Io0 = g(s0, 'CAPEX I0') + g(s0, 'Battery replacement net PV'); rng2 = np.random.default_rng(11); Kk = np.arange(n); pr = []; has22 = []
for b in range(400):
    rec = paths(Yn, 1, 3, rng2)[0][:Yn] if False else ((rng2.integers(0, Yn, size=-(-Yn // 3))[:, None] + np.arange(3)[None, :]) % Yn).ravel()[:Yn]
    idx = rec[paths(Yn, 5000, 3, rng2)]
    pvf = lambda c: (Mc[c][idx, Kk] * bt.disc).sum(1); lev = lambda x: bt.crf * x / bt.Wl
    LCs = lev(Io0 + pvf('OaM')) + lev(pvf('Eb') + pvf('CP') + pvf('EXC')) - lev(pvf('Es'))
    pr.append(rho(LCs, 1.0) - LCs.mean()); has22.append(int(yrs[0]) + 0 in () or any(int(yrs[j]) == 2022 for j in set(rec.tolist())))
pr = np.array(pr); has22 = np.array(has22)
prem0 = R['floors'][[i for i, r in enumerate(R['floors']) if r['design'] == 'Expected NPV' and r['p'] == 0 and r['lam'] == 1][0]]['floorA'] - R['floors'][[i for i, r in enumerate(R['floors']) if r['design'] == 'Expected NPV' and r['p'] == 0 and r['lam'] == 0][0]]['floorA']
R['premCI'] = dict(p05=np.percentile(pr, 5), p50=np.percentile(pr, 50), p95=np.percentile(pr, 95), mean=pr.mean(),
                   point=prem0, pct_point=100 * (pr < prem0).mean(), share_no22=1 - has22.mean(),
                   med_no22=np.median(pr[~has22]) if (~has22).any() else None, med_22=np.median(pr[has22]))
json.dump(R, open('numeros.json', 'w'), indent=1, default=float)
# third batch: TYNDP with the PV of 2009, and actual 2024 prices repeated (recent-past hold-out), battery 185
FS = lambda st, tag: f'results_summary_{st}_excl1_deg_crono_fx-{tag}_ee185_gurobi.csv'
def fut(d):
    return dict(NPV=g(d, 'NPV') / 1e6, IRR=g(d, 'IRR'), G=g(d, 'Grid payments G'), S=g(d, 'Export revenue S'), LCOE=g(d, 'Asset LCOE (Wl)'),
                LCs=g(d, 'Supply LCOE LCOE_s (Wl)'), L0=g(d, 'Grid-only LCOE 0 (Wl)'), PV=g(d, 'PV capacity'), C=g(d, 'BESS capacity C'))
for st in ('futuro_tyndp_pv09', 'futuro_r2024', 'futuro_tmy'):
    R[st] = []
    for tag, lab in D:
        if os.path.exists(FS(st, tag)): R[st].append(dict(label=lab, **fut(summ(FS(st, tag)))))
    fo = f'results_summary_{st}_excl1_deg_crono_ee185_gurobi.csv'
    if os.path.exists(fo): R[st + '_opt'] = fut(summ(fo))
d = summ('results_summary_futuro_tyndp_excl1_deg_crono_ee185_gurobi.csv'); R['tyndp_opt'].update(fut(d))
json.dump(R, open('numeros.json', 'w'), indent=1, default=float)
# battery at 125 USD/kWh (the cost of Applied Energy for a 2027 build): 17-year design, bootstrap and TYNDP-27/47
o125 = sims('17years_excl1_deg_cbess125_gurobi'); s125 = summ('results_summary_17years_excl1_deg_cbess125_gurobi.csv')
t125 = summ('results_summary_futuro_tyndp_excl1_deg_crono_fx-17years_excl1_deg_cbess125_gurobi_ee125_gurobi.csv')
R['c125'] = dict(C=g(s125, 'BESS capacity C'), PV=g(s125, 'PV capacity'), NPVopt=g(s125, 'NPV') / 1e6,
                 NPVmean=o125['NPV'].mean(), NPVsd=o125['NPV'].std(), LCOE=o125['LCOE'].mean() if 'LCOE' in o125 else None,
                 LCs=o125['LCs'].mean(), L0=o125['L0'].mean(),
                 floors=[dict(lam=l, **{f'floor{k}': prices(o125, l, l)[0][k] for k in 'ABC'}, **{f'V{k}': prices(o125, l, l)[1][k] - prices(o125, l, l)[0][k] for k in 'ABC'}) for l in (0, 0.5, 1)],
                 ty=fut(t125))
json.dump(R, open('numeros.json', 'w'), indent=1, default=float)
