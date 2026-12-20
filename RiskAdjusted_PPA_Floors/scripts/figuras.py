# Usage: python scripts/figuras.py   (after numeros.py; writes figures/*.pdf)
import os, json, numpy as np, matplotlib
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(os.path.join(HERE, '..', 'results'))
matplotlib.use('Agg'); import matplotlib.pyplot as plt
R = json.load(open('numeros.json')); NS = json.load(open('npv_samples.json'))
B, O, A, GR, INK = '#257de0', '#f47230', '#00b894', '#8a8f98', '#2b2f36'
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': '#b8bcc4', 'axes.labelcolor': INK, 'xtick.color': INK, 'ytick.color': INK,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': '#e6e8eb', 'grid.linewidth': 0.6,
                     'legend.frameon': False, 'font.family': 'DejaVu Sans'})
# Fig 1: divergence
fig, ax = plt.subplots(1, 2, figsize=(7.2, 3.1), gridspec_kw={'width_ratios': [1.25, 1]})
Y = R['years']; x = [r['year'] for r in Y]
ax[0].plot(x, [r['L0'] for r in Y], color=GR, lw=1.2, ls='--', label='Grid-only cost $LCOE_0$')
ax[0].plot(x, [r['LCOE'] for r in Y], 'o', color=O, ms=5, label='Asset LCOE', mec='white', mew=0.8)
ax[0].plot(x, [r['LCs'] for r in Y], 'o', color=B, ms=5, label='Cost of supply $LCOE_s$', mec='white', mew=0.8)
ax[0].set_ylabel('USD/MWh of load'); ax[0].set_title('(a) Optimum of each year of HIST-07/23', fontsize=9, loc='left')
ax[0].set_xticks(range(2007, 2024, 2)); ax[0].tick_params(axis='x', rotation=45); ax[0].legend(fontsize=7.5, loc='upper left')
S = R['sweep']; yy = np.arange(len(S))[::-1]
for k, r in enumerate(S):
    ax[1].plot([r['LCOE'], r['LCs']], [yy[k]] * 2, color='#c9ccd2', lw=2, zorder=1)
ax[1].scatter([r['LCOE'] for r in S], yy, color=O, s=26, zorder=2, edgecolor='white', lw=0.8, label='Asset LCOE')
ax[1].scatter([r['LCs'] for r in S], yy, color=B, s=26, zorder=2, edgecolor='white', lw=0.8, label='$LCOE_s$')
for k, r in enumerate(S):
    ax[1].text(r['LCs'] + 2.5, yy[k], f"{r['LCs'] - r['LCOE']:.0f}", va='center', fontsize=7, color=INK)
ax[1].set_yticks(yy); ax[1].set_yticklabels([r['case'].replace('x', '×') for r in S], fontsize=7.5)
ax[1].set_xlabel('USD/MWh of load'); ax[1].set_title('(b) 17-year design, parameter sweep', fontsize=9, loc='left'); ax[1].grid(axis='y', visible=False)
ax[1].set_xlim(20, 125)
fig.tight_layout(); fig.savefig('../figures/fig_divergence.pdf'); plt.close(fig)
# Fig 2: NPV distributions (bootstrap, 3-year blocks)
fig, ax = plt.subplots(figsize=(5.2, 2.8))
for tag, lab, c in [('17years_excl1_deg_gurobi', 'Expected NPV (5.5 MWh)', B), ('17years_excl1_deg_cvar0.8-0.5_gurobi', 'Owner CVaR, λ = 0.5 (2.8 MWh)', A),
                    ('17years_excl1_deg_cvar0.8-0.5dev_gurobi', 'Developer CVaR, λ = 0.5 (11.2 MWh)', O), ('publicado_excl1_deg_gurobi', 'Synthetic year (9.8 MWh)', GR)]:
    v = np.sort(NS[tag]); ax.plot(v, np.linspace(0, 1, len(v)), color=c, lw=2, label=lab)
ax.set_xlabel('NPV over a 20-year path [million USD]'); ax.set_ylabel('Cumulative probability'); ax.legend(fontsize=7.5, loc='lower right')
fig.tight_layout(); fig.savefig('../figures/fig_npvdist.pdf'); plt.close(fig)
# Fig 3: risk-adjusted floors and ceilings (history), and contract choice with heterogeneous preferences
fig, ax = plt.subplots(1, 2, figsize=(7.4, 3.0), gridspec_kw={'width_ratios': [1.25, 1]})
G = [r for r in R['floorgrid'] if r['p'] == 0.0]; lam = [r['lam'] for r in G]
for k, c, nm in [('A', B, 'A. Full-supply PPA'), ('B', O, 'B. On-site PPA'), ('C', A, 'C. Asset lease')]:
    ax[0].plot(lam, [r['floor' + k] for r in G], color=c, lw=2, label=f'{nm}, floor')
    ax[0].plot(lam, [r['ceil' + k] for r in G], color=c, lw=1.2, ls='--', label=f'{nm}, ceiling')
ax[0].set_xlabel('Weight on tail risk, λ (both parties)'); ax[0].set_ylabel('USD/MWh of load')
ax[0].set_title('(a) Floors and ceilings, HIST-07/23', fontsize=9, loc='left'); ax[0].legend(fontsize=6.3, loc='upper left', ncol=2)
ax[0].set_ylim(20, 200)
L = [0, 0.25, 0.5, 0.75, 1.0]; H = {(r['ld'], r['lh']): r for r in R['hetero']}
M = np.array([[H[(ld, lh)]['VA'] - H[(ld, lh)]['VC'] for lh in L] for ld in L])
im = ax[1].imshow(M, origin='lower', cmap='RdBu', vmin=-12, vmax=12, extent=[-0.125, 1.125, -0.125, 1.125])
for i, ld in enumerate(L):
    for j, lh in enumerate(L):
        r = H[(ld, lh)]; v = {k: r['V' + k] for k in 'ABC'}; m = max(v.values())
        best = '='.join(k for k in 'AC' if abs(v[k] - m) < 0.05)
        ax[1].text(lh, ld, best, ha='center', va='center', fontsize=7, color=INK)
ax[1].set_xticks(L); ax[1].set_yticks(L); ax[1].grid(False)
ax[1].set_xlabel('Prosumer, $\\lambda_h$'); ax[1].set_ylabel('Third party, $\\lambda_d$')
ax[1].set_title('(b) Widest range; colour $V_A - V_C$', fontsize=9, loc='left')
cb = fig.colorbar(im, ax=ax[1], fraction=0.046, pad=0.04); cb.ax.tick_params(labelsize=7); cb.set_label('USD/MWh', fontsize=7)
fig.tight_layout(); fig.savefig('../figures/fig_floors.pdf'); plt.close(fig)
# Fig 4: robustness frontier
fig, ax = plt.subplots(figsize=(6.0, 3.3))
Dd = [d for d in R['designs'] if 'TY_NPV' in d]
OFF = {'Expected NPV': (8, -12), 'Owner CVaR, $\\lambda=0.5$': (-150, -14), 'Designed in 2015': (8, 6),
       'Owner CVaR, $\\lambda=0.99$': (14, 22), 'Owner CVaR, $\\beta=0.9$, $\\lambda=0.99$': (-175, 22), 'Optimum of 2020': (-125, -18),
       'Developer CVaR, $\\lambda=0.5$': (8, 2), 'Developer CVaR, $\\lambda=0.99$': (-160, -4), 'Synthetic year': (8, 0), 'Minimax regret': (8, -4)}
for d in Dd:
    c = O if d['label'].startswith('Developer') else (A if d['label'].startswith('Owner') else B)
    ax.scatter(d['NPVmean'], d['TY_NPV'], s=20 + d['C'] / 120, color=c, alpha=0.85, edgecolor='white', lw=0.8, zorder=2)
    lab = d['label'].replace('$\\beta=', 'β = ').replace('$\\lambda=', 'λ = ').replace('$', '')
    ax.annotate(f"{lab} ({d['C'] / 1000:.1f} MWh)", (d['NPVmean'], d['TY_NPV']), xytext=OFF.get(d['label'], (6, 0)), textcoords='offset points', fontsize=6.6, color=INK,
                arrowprops=dict(arrowstyle='-', color='#b8bcc4', lw=0.6))
ax.axhline(0, color=GR, lw=0.8)
ax.set_xlabel('Mean NPV, bootstrap of HIST-07/23 [million USD]'); ax.set_ylabel('NPV under TYNDP-27/47 [million USD]')
ax.set_xlim(2.6, 4.5); ax.set_ylim(-3.3, 0.7)
fig.tight_layout(); fig.savefig('../figures/fig_frontier.pdf'); plt.close(fig)
# Fig 5: rolling out-of-sample test
fig, ax = plt.subplots(figsize=(5.6, 2.8)); O_ = R['oos']; xx = np.arange(len(O_)); w = 0.36
ax.bar(xx - w / 2, [o['ref_eval'] - o['design_eval'] for o in O_], w, color=B, label='Evaluation period', edgecolor='white', lw=1.5)
ax.bar(xx + w / 2, [o['ref_evx'] - o['design_evx'] for o in O_], w, color=O, label='Evaluation period without 2021–2022', edgecolor='white', lw=1.5)
for i, o in enumerate(O_):
    v = o['ref_eval'] - o['design_eval']; ax.text(i - w / 2, v + 0.015, f"{v:.2f}", ha='center', fontsize=7)
    v = o['ref_evx'] - o['design_evx']; ax.text(i + w / 2, max(v, 0) + 0.015, f"{v:.2f}", ha='center', fontsize=7)
ax.axhline(0, color=GR, lw=0.8)
ax.set_xticks(xx); ax.set_xticklabels([f"Designed with\n2007–{o['split']}" for o in O_], fontsize=7.5)
ax.set_ylabel('Loss against the 17-year design\n[million USD]'); ax.legend(fontsize=7.5, loc='upper left'); ax.grid(axis='x', visible=False)
fig.tight_layout(); fig.savefig('../figures/fig_oos.pdf'); plt.close(fig)
print('ok')
