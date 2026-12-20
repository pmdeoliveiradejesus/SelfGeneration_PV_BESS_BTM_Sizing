import csv, numpy as np, sys
i, e, n = 0.077, 0.025, 20
crf = i*(1+i)**n/((1+i)**n-1)
disc = (1+e)**np.arange(n)/(1+i)**np.arange(1,n+1)          # weight of constant-2024 flow in project year k
Wl = 8760.0  # MWh/yr
def summ(f): return {r['Variable']:r['Value'] for r in csv.DictReader(open(f))}
import os
CY = os.environ.get('EVAL_CY', '1') != '0'      # use the evaluation with the cycle-life cap when available
def load_eval(tag):
    f = f'eval_{tag}_cy.csv' if CY and os.path.exists(f'eval_{tag}_cy.csv') else f'eval_{tag}.csv'
    R = list(csv.DictReader(open(f)))
    years = sorted({int(r['year']) for r in R}); ks = sorted({int(r['k']) for r in R})
    cols = ['CF','Eb','Es','CP','EXC','Eb0','CP0','OaM','Xb','X0','Wb','Ws']
    M = {c: np.zeros((len(years), n)) for c in cols}
    for c in cols:
        tab = {(int(r['year']),int(r['k'])): float(r[c]) for r in R}
        for a,y in enumerate(years):
            M[c][a] = np.interp(np.arange(1,n+1), ks, [tab[(y,k)] for k in ks])
    return years, M
def analyse(tag, B=20000, alpha=0.5, seed=1):
    s = summ(f'results_summary_{tag}.csv'); Io = float(s['CAPEX I0']) + float(s['Battery replacement net PV'])
    years, M = load_eval(tag); Y = len(years)
    rng = np.random.default_rng(seed); idx = rng.integers(0, Y, size=(B, n))
    K = np.arange(n)
    pv = lambda c: (M[c][idx, K] * disc).sum(1)            # present value per path
    NPV = pv('CF') - Io
    lev = lambda x: crf*x/Wl                          # USD -> USD/MWh of load (Wl in MWh)
    LCOE = lev(Io + pv('OaM'))
    G = lev(pv('Eb') + pv('CP') + pv('EXC')); S = lev(pv('Es')); L0 = lev(pv('Eb0') + pv('CP0'))
    Xb = lev(pv('Xb')); X0 = lev(pv('X0'))
    LCs = LCOE + G - S; V = L0 - LCs
    # exact sequence-free expectation: every year equally likely each project year
    E = lambda c: (M[c].mean(0)*disc).sum()
    NPV_exp = E('CF') - Io
    # contracts priced on expected values, alpha share of V to developer
    Gm, Sm, L0m, LCOEm = G.mean(), S.mean(), L0.mean(), LCOE.mean(); Vm = L0m - (LCOEm + Gm - Sm)
    floors = {'A': LCOEm + Gm - Sm, 'B': LCOEm - Sm, 'C': LCOEm}
    out = {}
    for k in 'ABC':
        pi = floors[k] + alpha*Vm
        if k == 'A': dev = pi - (LCOE + G - S); pro = L0 - pi
        if k == 'B': dev = pi - (LCOE - S);     pro = L0 - pi - G
        if k == 'C': dev = pi - LCOE;            pro = L0 - pi - G + S
        out[k] = (pi, dev, pro)
    return dict(tag=tag, years=years, NPV=NPV, NPV_exp=NPV_exp, V=V, G=G, S=S, L0=L0, LCOE=LCOE, LCs=LCs, Xb=Xb, X0=X0, contracts=out, M=M, Io=Io)
def q(x,p): return np.percentile(x,p)
def cvar(x,a=5): t=q(x,a); return x[x<=t].mean()
if __name__ == '__main__':
    for tag in sys.argv[1:]:
        r = analyse(tag)
        N = r['NPV']/1e6
        print(f"\n=== {tag}: NPV mean {N.mean():.3f} (exact expectation {r['NPV_exp']/1e6:.3f}), sd {N.std():.3f}, P5 {q(N,5):.3f}, P95 {q(N,95):.3f}, P(NPV<0) {np.mean(N<0):.3f}")
        print(f"  LCOE {r['LCOE'].mean():.1f} | G {r['G'].mean():.1f}±{r['G'].std():.1f} S {r['S'].mean():.1f}±{r['S'].std():.1f} LCOEs {r['LCs'].mean():.1f}±{r['LCs'].std():.1f} L0 {r['L0'].mean():.1f}±{r['L0'].std():.1f} V {r['V'].mean():.1f}±{r['V'].std():.1f}  Xb {r['Xb'].mean():.1f}±{r['Xb'].std():.1f} X0 {r['X0'].mean():.1f}±{r['X0'].std():.1f}")
        print(f"  corr(Xb,S) {np.corrcoef(r['Xb'],r['S'])[0,1]:.2f}  corr(G,S) {np.corrcoef(r['G'],r['S'])[0,1]:.2f} corr(L0,V) {np.corrcoef(r['L0'],r['V'])[0,1]:.2f}")
        for k,(pi,dev,pro) in r['contracts'].items():
            print(f"  {k}: price {pi:6.1f} | developer mean {dev.mean():5.1f} sd {dev.std():5.1f} P5 {q(dev,5):6.1f} CVaR5 {cvar(dev):6.1f} | prosumer saving mean {pro.mean():5.1f} sd {pro.std():5.1f} P5 {q(pro,5):6.1f} CVaR5 {cvar(pro):6.1f}")
