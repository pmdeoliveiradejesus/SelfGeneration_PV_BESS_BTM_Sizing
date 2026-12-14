"""Figure 4: bargaining ranges of an on-site PPA (B) and an asset lease (C).

Left panels build the floor and the ceiling of each arrangement from the levelized
components of the NPV-maximizing design (Table 2 of the paper); right panels compare
the bargaining ranges of the three designs. Values in USD/MWh of load.
"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch

plt.rcParams.update({"font.family": "serif", "font.size": 12,
                     "axes.spines.top": False, "axes.spines.right": False})
C_COST, C_UP, C_DN, C_RES = "#4a4a4a", "#c0504d", "#4f81bd", "#1f1f1f"
L0 = 133.6
# asset LCOE, G, S for each design (Tables 2 and 5)
D = {"NPV-maximizing": (77.5, 31.9, 17.0),
     "NPV-maximizing,\nenergy only": (70.7, 45.4, 15.6),
     "Best under\nself-consumption rule": (59.43, 52.95, 10.32)}
VV = [41.2, 33.1, 31.5]  # V = LCOE_0 - LCOE_s from Tables 2 and 5 (unrounded components)


def bounds(arr, la, g, s):
    if arr == "B":
        return la - s, L0 - g
    return la, L0 - g + s


fig, axs = plt.subplots(2, 2, figsize=(11, 7.6),
                        gridspec_kw=dict(width_ratios=[1.05, 1], hspace=0.55, wspace=0.42,
                                         left=0.07, right=0.98, top=0.93, bottom=0.07))
la, g, s = D["NPV-maximizing"]
for row, arr in enumerate(["B", "C"]):
    ax = axs[row, 0]
    w = 0.6
    fl, ce = bounds(arr, la, g, s)
    if arr == "B":
        # floor: LCOE - S ; ceiling: LCOE0 - G
        ax.bar(0, la, w, color=C_COST)
        ax.bar(1, s, w, bottom=la - s, color=C_DN)
        ax.bar(2, fl, w, color=C_RES)
        ax.bar(3.4, L0, w, color="0.75")
        ax.bar(4.4, g, w, bottom=L0 - g, color=C_UP)
        ax.bar(5.4, ce, w, color="0.45")
        labels = ["Asset\nLCOE", "− exports\n$S$", "Floor", "Grid-only\n$LCOE_0$", "− grid\n$G$", "Ceiling"]
        vals = [(0, la, "77.5"), (1, la - s, "−17.0", "top"), (2, fl, "60.5"), (3.4, L0, "133.6"),
                (4.4, L0 - g, "−31.9", "top"), (5.4, ce, "101.7")]
        title = "B. On-site PPA: developer keeps the exports"
    else:
        # floor: LCOE ; ceiling: LCOE0 - G + S
        ax.bar(0, la, w, color=C_COST)
        ax.bar(1, fl, w, color=C_RES)
        ax.bar(2.4, L0, w, color="0.75")
        ax.bar(3.4, g, w, bottom=L0 - g, color=C_UP)
        ax.bar(4.4, s, w, bottom=L0 - g, color=C_DN)
        ax.bar(5.4, ce, w, color="0.45")
        labels = ["Asset\nLCOE", "Floor", "Grid-only\n$LCOE_0$", "− grid\n$G$", "+ exports\n$S$", "Ceiling"]
        vals = [(0, la, "77.5"), (1, fl, "77.5"), (2.4, L0, "133.6"), (3.4, L0 - g, "−31.9", "top"),
                (4.4, L0 - g + s, "+17.0"), (5.4, ce, "118.7")]
        title = "C. Asset lease: prosumer trades with the grid"
    for v in vals:
        x, y, t = v[0], v[1], v[2]
        top = len(v) > 3
        ax.text(x, y - 2 if top else y + 2, t, ha="center", va="top" if top else "bottom", fontsize=11)
    xs = [v[0] for v in vals]
    ax.add_patch(FancyArrowPatch((xs[-1] + 0.5, fl), (xs[-1] + 0.5, ce), arrowstyle="<->",
                                 mutation_scale=12, color="k", lw=1.1))
    ax.plot([xs[2] if arr == "B" else xs[1], xs[-1] + 0.5], [fl, fl], ls=":", color="0.4", lw=0.9)
    ax.text(xs[-1] + 0.6, (fl + ce) / 2, "$V$\n41.2", fontsize=11, va="center")
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_xlim(-0.5, xs[-1] + 1.3)
    ax.set_ylim(0, 150)
    ax.set_ylabel("USD/MWh of load", fontsize=11)
    ax.set_title(title, fontsize=12, loc="left")

    # right: ranges of the three designs
    ax2 = axs[row, 1]
    for k, (name, (la_, g_, s_)) in enumerate(D.items()):
        f_, c_ = bounds(arr, la_, g_, s_)
        yk = 2 - k
        col = C_UP if k == 0 else "0.6"
        ax2.plot([f_, c_], [yk, yk], color=col, lw=7, solid_capstyle="butt")
        ax2.plot([f_], [yk], "o", color=C_RES, ms=6, zorder=5)
        ax2.plot([c_], [yk], "s", color=C_RES, ms=6, zorder=5)
        ax2.text(f_ - 1.2, yk, f"{f_:.1f}", ha="right", va="center", fontsize=10)
        ax2.text(c_ + 1.2, yk, f"{c_:.1f}", ha="left", va="center", fontsize=10)
        ax2.text((f_ + c_) / 2, yk + 0.28, f"$V$ = {VV[k]:.1f}", ha="center", va="bottom", fontsize=10,
                 weight="bold" if k == 0 else "normal")
    ax2.set_yticks([2, 1, 0])
    ax2.set_yticklabels(list(D.keys()), fontsize=10)
    ax2.set_xlim(30, 140)
    ax2.set_ylim(-0.6, 2.8)
    ax2.set_xlabel("Contract price, USD/MWh of load (● floor, ■ ceiling)", fontsize=10)
    ax2.set_title("Bargaining range by design", fontsize=12, loc="left")
    ax2.spines["left"].set_visible(False)
    ax2.tick_params(axis="y", length=0)

if __name__ == "__main__":
    import os
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures", "fig_contracts.pdf")
    fig.savefig(out)
    fig.savefig("/tmp/fig_contracts.png", dpi=120)
