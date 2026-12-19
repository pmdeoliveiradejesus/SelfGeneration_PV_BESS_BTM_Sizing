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
ax[0].set_ylabel('USD/MWh of load'); ax[0].set_title('(a) Optimum of each year, 2007–2023', fontsize=9, loc='left')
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
for tag, lab, c in [('17years_excl1_deg_gurobi', 'Expected-NPV design (5.5 MWh)', B), ('17years_excl1_deg_cvar0.8-0.5_gurobi', 'CVaR design, λ = 0.5 (2.8 MWh)', A),
                    ('publicado_excl1_deg_gurobi', 'Synthetic-year design (9.8 MWh)', O), ('17years_excl1_deg_regret_gurobi', 'Minimax-regret design (18.6 MWh)', GR)]:
    v = np.sort(NS[tag]); ax.plot(v, np.linspace(0, 1, len(v)), color=c, lw=2, label=lab)
ax.set_xlabel('NPV over a 20-year path [million USD]'); ax.set_ylabel('Cumulative probability'); ax.legend(fontsize=7.5, loc='lower right')
fig.tight_layout(); fig.savefig('../figures/fig_npvdist.pdf'); plt.close(fig)
# Fig 3: risk-adjusted floors and ceilings
fig, ax = plt.subplots(1, 2, figsize=(7.2, 3.0), sharey=True)
for j, p in enumerate((0.0, 0.25)):
    G = [r for r in R['floorgrid'] if r['p'] == p]; lam = [r['lam'] for r in G]
    for k, c, nm in [('A', B, 'A. Full-supply PPA'), ('B', O, 'B. On-site PPA'), ('C', A, 'C. Asset lease')]:
        ax[j].plot(lam, [r['floor' + k] for r in G], color=c, lw=2, label=f'{nm}, floor')
        ax[j].plot(lam, [r['ceil' + k] for r in G], color=c, lw=1.2, ls='--', label=f'{nm}, ceiling')
    ax[j].set_xlabel('Weight on tail risk, λ'); ax[j].set_title(f"({'ab'[j]}) {'History only' if p == 0 else 'History, 25% probability of TYNDP'}", fontsize=9, loc='left')
ax[0].set_ylabel('USD/MWh of load'); ax[1].legend(fontsize=6.8, loc='center left', bbox_to_anchor=(1.0, 0.5))
fig.tight_layout(); fig.savefig('../figures/fig_floors.pdf'); plt.close(fig)
# Fig 4: robustness frontier
fig, ax = plt.subplots(figsize=(5.6, 3.1))
Dd = [d for d in R['designs'] if 'TY_NPV' in d]
OFF = {'Expected NPV': (10, -14), 'CVaR, $\\beta=0.8$, $\\lambda=0.5$': (-175, -16), 'Designed in 2015': (10, 4),
       'CVaR, $\\beta=0.8$, $\\lambda=1$': (6, 10), 'CVaR, $\\beta=0.9$, $\\lambda=1$': (-95, 4), 'Minimax regret': (10, -4)}
for d in Dd:
    ax.scatter(d['NPVmean'], d['TY_NPV'], s=20 + d['C'] / 120, color=B, alpha=0.85, edgecolor='white', lw=0.8, zorder=2)
    lab = d['label'].replace('$\\beta=', 'β = ').replace('$\\lambda=', 'λ = ').replace('$', '')
    ax.annotate(f"{lab} ({d['C'] / 1000:.1f} MWh)", (d['NPVmean'], d['TY_NPV']), xytext=OFF.get(d['label'], (6, 0)), textcoords='offset points', fontsize=6.8, color=INK,
                arrowprops=dict(arrowstyle='-', color='#b8bcc4', lw=0.6))
ax.axhline(0, color=GR, lw=0.8)
ax.set_xlabel('Mean NPV, historical bootstrap [million USD]'); ax.set_ylabel('NPV under TYNDP [million USD]')
ax.set_xlim(2.7, 4.5); ax.set_ylim(-3.3, 0.2)
fig.tight_layout(); fig.savefig('../figures/fig_frontier.pdf'); plt.close(fig)
# Fig 5: out-of-sample
names = [('Designed in 2015', 'Designed in 2015'), ('Expected NPV', '17-year design'), ('CVaR, $\\beta=0.8$, $\\lambda=0.5$', 'CVaR, λ = 0.5'), ('Synthetic year', 'Synthetic year')]
rows = [(lab, next(d for d in R['designs'] if d['label'] == k)) for k, lab in names]
H = R['hindsight1623']; rows.insert(1, ('Hindsight 2016–23', H))
fig, ax = plt.subplots(figsize=(5.6, 2.8)); xx = np.arange(len(rows)); w = 0.36
ax.bar(xx - w / 2, [r['p1623'] for _, r in rows], w, color=B, label='2016–2023', edgecolor='white', lw=1.5)
ax.bar(xx + w / 2, [r['p1623x'] for _, r in rows], w, color=O, label='2016–2023 without 2021–2022', edgecolor='white', lw=1.5)
for i, (_, r) in enumerate(rows):
    ax.text(i - w / 2, r['p1623'] + 0.07, f"{r['p1623']:.2f}", ha='center', fontsize=7); ax.text(i + w / 2, r['p1623x'] + 0.07, f"{r['p1623x']:.2f}", ha='center', fontsize=7)
ax.set_xticks(xx); ax.set_xticklabels([n for n, _ in rows], fontsize=7.5); ax.set_ylabel('Expected NPV [million USD]'); ax.set_ylim(0, 6); ax.legend(fontsize=7.5, ncol=2, loc='upper center'); ax.grid(axis='x', visible=False)
fig.tight_layout(); fig.savefig('../figures/fig_oos.pdf'); plt.close(fig)
print('ok')
