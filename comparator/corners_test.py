"""Part 3.1b: decision time over process corners, temperature and input common mode.

Corners: tt (typical), ss (slow nmos + slow pmos), ff (fast + fast),
sf (slow nmos + fast pmos), fs (fast nmos + slow pmos); temperatures -40, 27, 125 C.
Input difference 1 mV (about 1/4 LSB) and 10 uV (worst case near a code edge).
Saves docs/images/comp_03_corners.png.
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from spice import run, header, HERE

T = 83.334e-9
SPEC = 33e-9
CORNERS = ["tt", "ss", "ff", "sf", "fs"]
TEMPS = [-40, 27, 125]
OUT = HERE.parent / "docs" / "images"


def decision_time(corner, temp, vd, vcm=0.6, vdd=1.2):
    net = header(corner, temp) + f"""
Vdd  vdd 0 {vdd}
Vclk clk 0 pulse(0 {vdd} {T/2} 50p 50p {T/2 - 50e-12} {T})
Vinp inp 0 {vcm + vd/2}
Vinn inn 0 {vcm - vd/2}
X1 clk inp inn outp outn vdd 0 strongarm
Cp outp 0 10f
Cn outn 0 10f
.control
tran 2p {T}
meas tran tdec TRIG v(clk) VAL={vdd/2} RISE=1 TARG v(outp) VAL={vdd/2} RISE=1
.endc
.end
"""
    meas, _ = run(net, "corner")
    return meas.get("tdec", np.nan)


# ---- 1. corners x temperature ------------------------------------------------
res = {}
print("Decision time (ps), input 1 mV / 10 uV, common mode 0.6 V, vdd 1.2 V")
print("corner |   -40 C      |    27 C      |   125 C")
for c in CORNERS:
    row = []
    for t in TEMPS:
        res[(c, t)] = (decision_time(c, t, 1e-3), decision_time(c, t, 10e-6))
        row.append(f"{res[(c, t)][0] * 1e12:5.0f} / {res[(c, t)][1] * 1e12:5.0f}")
    print(f"  {c}   | " + " | ".join(row))
worst = max(res.items(), key=lambda kv: kv[1][1])
print(f"worst case: {worst[0][0]} at {worst[0][1]} C, {worst[1][1] * 1e12:.0f} ps at 10 uV "
      f"-> margin x{SPEC / worst[1][1]:.0f} to the 33 ns spec")

# ---- 2. input common mode (tt, 27 C) ------------------------------------------
vcms = np.round(np.arange(0.40, 1.01, 0.05), 2)
cm = [decision_time("tt", 27, 1e-3, vcm=v) for v in vcms]
print("\nCommon mode sweep (tt, 27 C, 1 mV):")
for v, d in zip(vcms, cm):
    print(f"  vcm {v:.2f} V -> {d * 1e12:7.0f} ps" if np.isfinite(d) else f"  vcm {v:.2f} V -> no decision")

# ---- plots ------------------------------------------------------------------
fig, ax = plt.subplots(1, 2, figsize=(12, 4))
x = np.arange(len(CORNERS))
for i, t in enumerate(TEMPS):
    ax[0].bar(x + (i - 1) * 0.27, [res[(c, t)][1] * 1e12 for c in CORNERS], 0.27, label=f"{t} C")
ax[0].set_xticks(x, CORNERS)
ax[0].set(ylabel="Decision time at 10 uV (ps)", title="Corners and temperature (spec 33 000 ps)")
ax[0].legend(); ax[0].grid(alpha=0.3, axis="y")
ax[1].plot(vcms, np.array(cm) * 1e12, "o-")
ax[1].axvline(0.6, color="gray", ls=":", label="ADC common mode 0.6 V")
ax[1].set(xlabel="Input common mode (V)", ylabel="Decision time at 1 mV (ps)",
          title="Common mode range (tt, 27 C)")
ax[1].set_yscale("log"); ax[1].legend(); ax[1].grid(alpha=0.3, which="both")
fig.tight_layout(); fig.savefig(OUT / "comp_03_corners.png", dpi=120)
print("\nsaved comp_03_corners.png in docs/images")
