import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch
plt.rcParams.update({"font.family":"serif","font.size":14,"axes.spines.top":False,"axes.spines.right":False})
C_COST,C_UP,C_DN,C_RES="#4a4a4a","#c0504d","#4f81bd","#1f1f1f"
LA,G,S,L0=77.5,31.9,17.0,133.6; LS=LA+G-S
fig=plt.figure(figsize=(10,4.0))
#fig.suptitle("PPA floor price for a prosumer from NPV-maximizing sizing and dispatch of PV + battery",fontsize=15,y=0.985)
# left: decomposition
ax=fig.add_axes([0.08,0.17,0.36,0.74])
w=0.62
ax.bar(0,LA,w,color=C_COST); ax.bar(1,G,w,bottom=LA,color=C_UP); ax.bar(2,S,w,bottom=LA+G-S,color=C_DN); ax.bar(3,LS,w,color=C_RES)
for x0,y in [(0,LA),(1,LA+G),(2,LS)]: ax.plot([x0+w/2,x0+1-w/2],[y,y],color="0.5",lw=0.8)
ax.text(0,LA+2,"77.5",ha="center",va="bottom",fontsize=13); ax.text(1,LA+G+2,"+31.9",ha="center",va="bottom",fontsize=13)
ax.text(2,LS-2,"−17.0",ha="center",va="top",fontsize=13); ax.text(3,LS+2,"92.4",ha="center",va="bottom",fontsize=13,weight="bold")
ax.axhline(L0,ls="--",color="0.35",lw=1.2); ax.text(-0.45,L0+2.5,"Grid-only cost $LCOE_0$ = 133.6",fontsize=12)
ax.add_patch(FancyArrowPatch((3.55,LS),(3.55,L0),arrowstyle="<->",mutation_scale=14,color="k",lw=1.2))
ax.text(3.62,(LS+L0)/2,"$V$\n41.2",fontsize=13,va="center")
ax.set_xticks(range(4)); ax.set_xticklabels(["Asset\nLCOE","+ grid\n$G$","− exports\n$S$","Supply\n$LCOE_s$"],fontsize=12)
ax.set_xlim(-0.55,4.1); ax.set_ylim(0,150); ax.set_ylabel("USD/MWh of load",fontsize=13); ax.tick_params(axis="y",labelsize=12)
ax.set_title("Levelized cost of supply",fontsize=14)
# right: price line
ax2=fig.add_axes([0.50,0.17,0.48,0.74]); ax2.set_xlim(85,140); ax2.set_ylim(0.5,10.5); ax2.axis("off")
ax2.set_title("Full-supply PPA prices (USD/MWh)",fontsize=14)
y=5.2
ax2.plot([85,140],[y,y],color="0.3",lw=1.2)
for t in range(90,141,10):
    ax2.plot([t,t],[y-0.18,y+0.18],color="0.3",lw=1); ax2.text(t,y-0.5,str(t),ha="center",va="top",fontsize=11,color="0.3")
ax2.fill_between([LS,L0],y-0.12,y+0.12,color=C_UP,alpha=0.85,lw=0)
def mark(x,lab,up,c="k",bold=False):
    ax2.plot([x],[y],"o",color=c,ms=8,zorder=5)
    if not lab: return
    yy=y+1.1 if up else y-2.4
    ax2.annotate(lab,(x,y),(x,yy),ha="center",va="bottom" if up else "top",fontsize=12,weight="bold" if bold else "normal",
                 arrowprops=dict(arrowstyle="-",color="0.5",lw=0.8))
mark(LS,"Floor\n= $LCOE_s$\n92.4",False,C_RES,True)
mark(102.1,"Self-consumption\nrule\n102.1",True,"0.45")
mark(112.2,"",True,"0.45")
ax2.annotate("Ember\ndesign\n112.2",(112.2,y),(118.5,y+1.1),ha="center",va="bottom",fontsize=12,arrowprops=dict(arrowstyle="-",color="0.5",lw=0.8))
mark(L0,"Ceiling\n= $LCOE_0$\n133.6",False,C_RES,True)
ax2.annotate("",(LS,y+4.0),(L0,y+4.0),arrowprops=dict(arrowstyle="<->",lw=1.2,color=C_UP))
ax2.text((LS+L0)/2,y+4.25,"Surplus $V = NPV\\cdot CRF/W_L$ = 41.2",ha="center",va="bottom",fontsize=12.5,color=C_UP)
ax2.annotate("",(LS,y-1.75),(102.1,y-1.75),arrowprops=dict(arrowstyle="<->",lw=1.2,color=C_DN))
ax2.text(103.2,y-1.75,"value of optimal sizing\nand dispatch: 9.7",ha="left",va="center",fontsize=11.5,color=C_DN)
#fig.text(0.5,0.015,"1 MW data center, Madrid, 2024 prices. Self-consumption rule: best design operated without price arbitrage.\nUnder risk neutrality, the same $V$ holds for a full-supply PPA, an on-site PPA, and a lease.",ha="center",va="bottom",fontsize=10.5,color="0.25",linespacing=1.3)
fig.savefig("figures/fig_floor.pdf"); 
