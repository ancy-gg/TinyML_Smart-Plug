"""Figure 4: socket-heating protection trials at about 11 A and 13 A.

Redraws the thesis Chapter 4 protection plots (protect_4 = WH + 3 lamps,
about 11 A; protect_5 = WH + 4 lamps, about 13 A) as one figure with the
two panels stacked vertically, sized for the MJST text width.

Usage (from manuscript/mjst):
    python3 figures/make_socket_heating.py figures/socket_heating.png
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

DATA = Path(__file__).resolve().parents[2] / "adnu" / "figures" / "ch4" / "data"
TRIP = 40.0

plt.rcParams.update({
    "font.family": "Times New Roman",
    "mathtext.fontset": "stix",
    "font.size": 8,
    "axes.linewidth": 0.6,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.major.size": 2.5,
    "ytick.major.size": 2.5,
})

COLOR = {"normal": "#1f3f80", "corroded": "#b3261e"}
STYLE = {
    "ntc": dict(ls=(0, (1, 1.2)), lw=1.1),
    "estimated": dict(ls="-", lw=1.6),
    "terminal": dict(ls=(0, (4, 2)), lw=1.0),
}


def load(path):
    lines = path.read_text().split("\n")
    head = lines[0].split()
    cols = {h: [] for h in head}
    for line in lines[1:]:
        if line.strip():
            for h, v in zip(head, line.split()):
                cols[h].append(float(v))
    return cols


def panel(ax, idx, xmax, label):
    for cond in ("normal", "corroded"):
        d = load(DATA / f"protect_{idx}_{cond}.dat")
        for key in ("ntc", "estimated", "terminal"):
            ax.plot(d["time"], d[key], color=COLOR[cond], **STYLE[key],
                    solid_capstyle="butt", dash_capstyle="butt")
    ax.axhline(TRIP, color="black", lw=0.7, ls=(0, (6, 2, 1, 2)))
    ax.set_xlim(0, xmax)
    ax.set_ylim(26, 58)
    ax.set_yticks(range(30, 58, 5))
    ax.set_ylabel("Temperature (°C)")
    ax.grid(True, lw=0.3, color="0.85")
    ax.set_axisbelow(True)
    ax.text(0.985, 0.95, label, transform=ax.transAxes, va="top", ha="right",
            fontsize=8.5, fontweight="bold")


def main(out):
    fig, (a, b) = plt.subplots(2, 1, figsize=(3.65, 4.75))
    panel(a, 4, 60, "(a) about 11 A")
    panel(b, 5, 48, "(b) about 13 A")
    b.set_xlabel("Time (min)")

    k = "black"
    handles = [
        Line2D([], [], color=COLOR["normal"], lw=1.6),
        Line2D([], [], color=COLOR["corroded"], lw=1.6),
        Line2D([], [], color=k, **STYLE["estimated"]),
        Line2D([], [], color=k, **STYLE["ntc"]),
        Line2D([], [], color=k, **STYLE["terminal"]),
        Line2D([], [], color=k, lw=0.7, ls=(0, (6, 2, 1, 2))),
    ]
    labels = ["Normal socket", "Corroded socket", "Socket estimate",
              "Thermistor", "Infrared terminal", "40 °C trip threshold"]
    # column-major fill: put the two condition colours in the first column
    fig.legend(handles, labels, loc="upper center", ncol=3, frameon=False,
               fontsize=7.2, handlelength=2.4, columnspacing=1.0,
               handletextpad=0.5, bbox_to_anchor=(0.53, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.93), h_pad=0.9)
    fig.savefig(out, dpi=600)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "socket_heating.png")
