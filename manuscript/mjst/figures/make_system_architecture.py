import sys, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 8})
W, H = 6.2, 3.76
fig = plt.figure(figsize=(W, H)); ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
def box(x, y, w, h, text, bold_first=True, ls="-", lw=0.9, fs=8, fill="white", align="center"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.05", fc=fill, ec="black", lw=lw, ls=ls))
    lines = text.split("\n")
    if bold_first:
        n = len(lines); lh = 0.135
        y0 = y + h / 2 + (n - 1) * lh / 2
        for i, t in enumerate(lines):
            ax.text(x + w / 2, y0 - i * lh, t, ha="center", va="center", fontsize=fs, weight="bold" if i == 0 else "normal")
    return (x, y, w, h)
def arrow(p, q, ls="-", both=False):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=("<|-|>" if both else "-|>"), mutation_scale=8, lw=0.9, color="black", ls=ls, shrinkA=0, shrinkB=0))
# smart plug enclosure
ax.add_patch(FancyBboxPatch((0.05, 1.32), W - 0.1, 2.38, boxstyle="round,pad=0,rounding_size=0.06", fc="white", ec="black", lw=1.2))
ax.text(0.15, 3.58, "Smart plug: all protection decisions are made on the device", ha="left", va="center", fontsize=8.5, weight="bold")
# sensing column
sx, sw, sh = 0.18, 1.6, 0.56
v = box(sx, 2.78, sw, sh, "Voltage sensing\nZMPT101B transformer")
c = box(sx, 2.12, sw, sh, "Current sensing\nACS37035, low-pass filter,\nMCP3204 ADC (27 kHz)")
t = box(sx, 1.46, sw, sh, "Temperature sensing\n10 kΩ NTC thermistor\nnear the plug contact")
# controller
cx, cw = 2.12, 1.86
box(cx, 1.46, cw, 1.88, "ESP32-S3 controller\n\nOverload persistence score\nSocket-temperature estimate\nLoad-context model\nRandom Forest arc detector\nwith physics rules\nFault latch")
for b in (v, c, t):
    arrow((b[0] + b[2], b[1] + b[3] / 2), (cx, b[1] + b[3] / 2))
# actuation column
ox, ow = 4.32, 1.72
l = box(ox, 2.78, ow, 0.56, "Trip latch\n74HC74 flip-flop + AND gate")
r = box(ox, 2.12, ow, 0.56, "Solid-state relay\n40 A, outlet switching")
a = box(ox, 1.46, ow, 0.56, "Local alerts\nOLED display, buzzer")
arrow((cx + cw, 3.06), (ox, 3.06)); arrow((cx + cw, 1.74), (ox, 1.74))
arrow((ox + ow / 2, 2.78), (ox + ow / 2, 2.68))
# mains path
ax.text(ox + ow / 2, 1.99 - 0.0, "", ha="center")
# cloud chain
ax.text(W/2, 0.1, "Cloud services (dashed): monitoring, logging, and labeling only; no protection role", ha="center", va="center", fontsize=8.5, weight="bold")
cy, chh = 0.3, 0.66
g = box(0.18, cy, 1.6, chh, "Wi-Fi link\nTelemetry upload,\ncommands to the device", ls="--")
f = box(2.12, cy, 1.86, chh, "Firebase database\nLogged readings, fault\nevents, waveform frames", ls="--")
p = box(4.32, cy, 1.72, chh, "Progressive web app\nMonitoring, alerts,\narc-frame labeling", ls="--")
ym = 1.15
ax.plot([cx + 0.45, cx + 0.45, g[0] + g[2] / 2], [1.46, ym, ym], color="black", lw=0.9, ls="--")
arrow((g[0] + g[2] / 2, ym), (g[0] + g[2] / 2, cy + chh), ls="--")
arrow((cx + 0.45, ym), (cx + 0.45, 1.46), ls="--")
arrow((g[0] + g[2], cy + chh / 2), (2.12, cy + chh / 2), ls="--", both=True)
arrow((f[0] + f[2], cy + chh / 2), (4.32, cy + chh / 2), ls="--", both=True)
fig.savefig(sys.argv[1], dpi=600)
