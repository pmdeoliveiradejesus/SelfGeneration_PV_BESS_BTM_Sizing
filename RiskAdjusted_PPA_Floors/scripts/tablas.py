# Usage: python scripts/tablas.py <output folder>   (writes the LaTeX tables of the paper from results/numeros.json)
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); R = json.load(open(os.path.join(HERE, '..', 'results', 'numeros.json')))
OUT = sys.argv[1] if len(sys.argv) > 1 else '.'
f1 = lambda x: f"{x:.1f}".replace('-', '$-$'); f2 = lambda x: f"{x:.2f}".replace('-', '$-$')
def w(name, s): open(os.path.join(OUT, name), 'w').write(s)
D = {d['label']: d for d in R['designs']}
# sweep
rows = []
for r in R['sweep']:
    lab = r['case'].replace(' x', ' $\\times$').replace('Battery ', 'Battery ').replace(', spot', ', spot')
    rows.append(f"{lab} & {f2(r['NPV'])} & {r['PV']/1000:.1f} & {r['C']/1000:.1f} & {f1(r['LCOE'])} & {f1(r['G'])} & {f1(r['S'])} & {f1(r['LCs'])} & {f1(r['G']-r['S'])} \\\\")
    if r['case'] == 'Daily spread x1.5': rows.append('\\midrule')
w('tab_sweep.tex', '\n'.join(rows) + '\n')
# 3x3 gap map
S = {r['case']: r for r in R['sweep']}
def gap(cb, pl):
    if cb == 185: key = {0.75: 'Spot level x0.75', 1.0: 'Base', 1.25: 'Spot level x1.25'}[pl]
    elif pl == 1.0: key = f'Battery {cb}'
    else: key = f'Battery {cb}, spot x{pl:g}'
    r = S[key]; return r['G'] - r['S'], r['C'] / 1000
rows = []
for cb in (120, 185, 250):
    cells = [f"{f1(gap(cb, pl)[0])} ({gap(cb, pl)[1]:.1f})" for pl in (0.75, 1.0, 1.25)]
    rows.append(f"{cb} & " + ' & '.join(cells) + ' \\\\')
w('tab_gapmap.tex', '\n'.join(rows) + '\n')
# bootstrap by design
order = ['Expected NPV', 'Owner CVaR, $\\lambda=0.5$', 'Owner CVaR, $\\lambda=0.99$', 'Owner CVaR, $\\beta=0.9$, $\\lambda=0.99$',
         'Developer CVaR, $\\lambda=0.5$', 'Developer CVaR, $\\lambda=0.99$', 'Minimax regret', 'Designed in 2015', 'Synthetic year', 'Optimum of 2020', 'Optimum of 2022']
rows = []
for k in order:
    d = D[k]
    rows.append(f"{k} & {d['C']/1000:.1f} & {f2(d['NPVmean'])} & {f2(d['NPVsd'])} & {f2(d['NPVp5'])} & {f2(d['worst'])} & {f1(d['LCs'])} & {f1(d['LCsd'])} & {f1(d['V'])} & {f1(d['Vsd'])} \\\\")
w('tab_bootstrap.tex', '\n'.join(rows) + '\n')
# floors, history only
rows = []
for r in R['floors']:
    if r['design'] != 'Expected NPV' or r['p'] != 0: continue
    lam = {0: '0', 0.5: '0.5', 1: '1'}[r['lam']]
    rows.append(f"{lam} & " + ' & '.join(f"{f1(r['floor'+k])} & {f1(r['ceil'+k])} & {f1(r['ceil'+k]-r['floor'+k])}" for k in 'ABC') + ' \\\\')
w('tab_floors.tex', '\n'.join(rows) + '\n')
# heterogeneous preferences
H = {(r['ld'], r['lh']): r for r in R['hetero']}; rows = []
for ld in (0, 0.25, 0.5, 0.75, 1.0):
    cells = []
    for lh in (0, 0.25, 0.5, 0.75, 1.0):
        r = H[(ld, lh)]; V = {k: r['V' + k] for k in 'ABC'}; m = max(V.values())
        best = '='.join(k for k in 'AC' if abs(V[k] - m) < 0.05) or max(V, key=V.get)
        cells.append(f"{best} {f1(m)}")
    rows.append(f"{ld:g} & " + ' & '.join(cells) + ' \\\\')
w('tab_hetero.tex', '\n'.join(rows) + '\n')
# designs
rows = []
for k in order[:7]:
    d = D[k]; rows.append(f"{k} & {d['PV']/1000:.2f} & {d['C']/1000:.2f} & {d['Pinv']/1000:.2f} & {d['P1']:.0f} & {d['P2']:.0f} & {f1(d['LCOE'])} & {f1(d['sdGS'])} & {f1(d['Vsd'])} \\\\")
w('tab_designs.tex', '\n'.join(rows) + '\n')
# rolling out-of-sample
rows = []
for o in R['oos']:
    loss = o['ref_eval'] - o['design_eval']; lossx = o['ref_evx'] - o['design_evx']
    rows.append(f"2007--{o['split']} & {o['split']+1}--2023 & {o['C']/1000:.1f} & {f2(o['design_eval'])} & {f2(o['ref_eval'])} & {f2(loss)} ({100*loss/o['ref_eval']:.1f}\\,\\%) & {f2(lossx)} \\\\")
w('tab_oos.tex', '\n'.join(rows) + '\n')
# TYNDP stress test
ST = {r['label']: r for r in R['stress']}; rows = []
rows.append(f"Optimal for TYNDP & {R['tyndp_opt']['C']/1000:.1f} & --- & {f2(R['tyndp_opt']['NPV'])} & {R['tyndp_opt']['IRR']:.1f} & --- & {f1(R['tyndp_opt']['LCs'])} & --- & --- & {f1(R['tyndp_opt']['L0'] - R['tyndp_opt']['LCs'])} \\\\")
for k in ['Owner CVaR, $\\beta=0.9$, $\\lambda=0.99$', 'Optimum of 2020', 'Owner CVaR, $\\lambda=0.99$', 'Owner CVaR, $\\lambda=0.5$', 'Designed in 2015', 'Expected NPV',
          'Developer CVaR, $\\lambda=0.5$', 'Developer CVaR, $\\lambda=0.99$', 'Synthetic year', 'Minimax regret']:
    d = D[k]; s = ST[k]
    rows.append(f"{k} & {d['C']/1000:.1f} & {f2(d['NPVmean'])} & {f2(d['TY_NPV'])} & {f1(d['TY_IRR'])} & {f1(s['hist_floorA'])} & {f1(s['ty_floorA'])} & {f1(s['hist_floorB'])} & {f1(s['ty_floorB'])} & {f1(s['ty_V'])} \\\\")
w('tab_tyndp.tex', '\n'.join(rows) + '\n')
print('tables written to', OUT)
