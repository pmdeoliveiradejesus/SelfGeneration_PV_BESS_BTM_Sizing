"""Fig. 2 of the paper: daily load dispatch by source over 17 years (reads the hourly solutions of
cases M1 and M2, .csv or .csv.gz). Writes fig_daily_17years.pdf/.png."""
import os, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'serif','font.size':8})
def shares(f):
    if not os.path.exists(f) and os.path.exists(f + '.gz'):
        f = f + '.gz'
    d=pd.read_csv(f, usecols=['Pb','Ppv','Pd','Pc','Ps'])
    L=1000.0
    g=np.minimum(d.Pb.values, L)
    b=np.minimum(d.Pd.values, L-g)
    s=L-g-b
    n=len(d)//24
    r=lambda x: x.reshape(n,24).sum(1)/(24*L)*100
    return r(s), r(b), r(g)
cases=[('solution_multianual_17years_MILP_Gurobi_ciclico.csv','(a) Without degradation'),
       ('solution_multianual_17years_MILP_Gurobi_ciclico_deg-base.csv','(b) With degradation')]
fig,axs=plt.subplots(2,1,figsize=(7.2,4.4),sharex=True)
cols=['#ED7D31','#FFC000','#4472C4']
out={}
for ax,(f,t) in zip(axs,cases):
    s,b,g=shares(f); out[t]=(s,b,g)
    x=np.arange(len(s))
    ax.stackplot(x,s,b,g,colors=cols,linewidth=0,labels=['Solar direct','BESS discharge','Energy imported'])
    ax.set_ylim(0,100); ax.set_xlim(0,len(s)); ax.set_ylabel('Share of daily load (%)')
    ax.set_title(t,loc='left',fontsize=8)
    for k in range(1,17): ax.axvline(k*365,color='k',lw=0.4,alpha=0.6)
axs[1].set_xticks([k*365+182 for k in range(17)]); axs[1].set_xticklabels([str(2007+k) for k in range(17)],rotation=0,fontsize=6.5)
axs[0].legend(loc='upper center',bbox_to_anchor=(0.5,1.33),ncol=3,frameon=False)
fig.tight_layout(); fig.savefig('fig_daily_17years.pdf'); fig.savefig('fig_daily_17years.png',dpi=130)
for t,(s,b,g) in out.items():
    print(t, 'mean solar %.1f bess %.1f grid %.1f | max solar %.1f | days grid>90%%: %d | max grid %.1f'%(s.mean(),b.mean(),g.mean(),s.max(),(g>90).sum(),g.max()))
