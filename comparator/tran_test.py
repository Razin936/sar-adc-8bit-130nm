"""Part 3.1a: first transient of the StrongARM comparator.

1. Waveforms: 12 MHz clock (as in the ADC), input difference +1 mV in the first
   evaluation and -1 mV in the second, input common mode 0.6 V.
2. Decision time versus input difference (100 mV down to 10 uV).
Saves docs/images/comp_01_waveforms.png and comp_02_decision_time.png.
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from spice import run, header, HERE

T = 83.334e-9                    # 12 MHz clock period
VCM = 0.6
OUT = HERE.parent / "docs" / "images"
OUT.mkdir(parents=True, exist_ok=True)

# ---- 1. waveforms -----------------------------------------------------------
vd = 1e-3
net = header() + f"""
Vdd  vdd 0 1.2
Vclk clk 0 pulse(0 1.2 {T/2} 50p 50p {T/2 - 50e-12} {T})
* input difference: +vd during the 1st evaluation, -vd during the 2nd
Vinp inp 0 pulse({VCM + vd/2} {VCM - vd/2} {T} 50p 50p {T - 50e-12} {2*T})
Vinn inn 0 pulse({VCM - vd/2} {VCM + vd/2} {T} 50p 50p {T - 50e-12} {2*T})
X1 clk inp inn outp outn vdd 0 strongarm
Cp outp 0 10f
Cn outn 0 10f
.control
set wr_singlescale
set wr_vecnames
tran 5p {2*T}
wrdata waves_data.txt v(clk) v(x1.x) v(x1.y) v(x1.p) v(x1.q) v(outp) v(outn)
meas tran t_pos TRIG v(clk) VAL=0.6 RISE=1 TARG v(outp) VAL=0.6 RISE=1
meas tran t_neg TRIG v(clk) VAL=0.6 RISE=2 TARG v(outn) VAL=0.6 RISE=1
.endc
.end
"""
meas, d = run(net, "waves")
print(f"+1 mV: outp rises {meas['t_pos'] * 1e12:.0f} ps after the clock edge")
print(f"-1 mV: outn rises {meas['t_neg'] * 1e12:.0f} ps after the clock edge")

t = d["time"] * 1e9
fig, ax = plt.subplots(3, 2, figsize=(11, 7), sharex="col", sharey="row")
for col, (edge, label) in enumerate([(T / 2, "+1 mV: outp wins"), (1.5 * T, "-1 mV: outn wins")]):
    e = edge * 1e9
    m = (t > e - 0.3) & (t < e + 1.5)                       # zoom: the decision is sub-ns
    tz = (t[m] - e) * 1e3                                    # ps after the clock edge
    ax[0, col].plot(tz, d["v(clk)"][m], color="gray")
    ax[0, col].set_title(f"Evaluation {col + 1}: input {label}")
    for n in ("p", "q", "x", "y"):
        ax[1, col].plot(tz, d[f"v(x1.{n})"][m], label=n)
    ax[2, col].plot(tz, d["v(outp)"][m], label="outp")
    ax[2, col].plot(tz, d["v(outn)"][m], label="outn")
    ax[2, col].set_xlabel("Time after clock edge (ps)")
ax[0, 0].set_ylabel("clk (V)"); ax[1, 0].set_ylabel("internal (V)"); ax[2, 0].set_ylabel("outputs (V)")
ax[1, 1].legend(ncol=4, fontsize=8, loc="upper right"); ax[2, 1].legend(fontsize=8, loc="center right")
for a in ax.flat:
    a.grid(alpha=0.3)
fig.suptitle("StrongARM comparator in IHP SG13G2, 1.2 V, 12 MHz clock, common mode 0.6 V")
fig.tight_layout(); fig.savefig(OUT / "comp_01_waveforms.png", dpi=120)

# ---- 2. decision time versus input difference --------------------------------
# Both polarities: for a symmetric circuit +vd must make outp win and -vd outn,
# with the same delay. Tight solver tolerances, because at microvolt inputs the
# default accuracy (reltol 1e-3) can act like a hidden offset of the simulator.
vds = [100e-3, 10e-3, 1e-3, 100e-6, 10e-6, 1e-6]
delays = []
print("input        | outp wins at +vd | outn wins at -vd")
for v in vds:
    row = []
    for sign, out in ((+1, "outp"), (-1, "outn")):
        net = header() + f"""
.option reltol=1e-5 vntol=1e-8 abstol=1e-13
Vdd  vdd 0 1.2
Vclk clk 0 pulse(0 1.2 {T/2} 50p 50p {T/2 - 50e-12} {T})
Vinp inp 0 {VCM + sign * v/2}
Vinn inn 0 {VCM - sign * v/2}
X1 clk inp inn outp outn vdd 0 strongarm
Cp outp 0 10f
Cn outn 0 10f
.control
tran 1p {T/2 + 3e-9}
meas tran tdec TRIG v(clk) VAL=0.6 RISE=1 TARG v({out}) VAL=0.6 RISE=1
.endc
.end
"""
        meas, _ = run(net, "delay")
        row.append(meas.get("tdec", np.nan))
    delays.append(np.nanmean(row))
    txt = ["   wrong side!  " if np.isnan(r) else f"{r * 1e12:9.0f} ps     " for r in row]
    print(f"{v * 1e3:9.4f} mV | {txt[0]} | {txt[1]}")

fig, ax = plt.subplots(figsize=(7, 4))
ax.semilogx(np.array(vds) * 1e3, np.array(delays) * 1e9, "o-")
ax.axhline(33, color="red", ls=":", label="Spec: 33 ns")
ax.set(xlabel="Input difference (mV)", ylabel="Decision time (ns)",
       title="Decision time grows only with log(1 / input)")
ax.set_yscale("log"); ax.grid(alpha=0.3, which="both"); ax.legend()
fig.tight_layout(); fig.savefig(OUT / "comp_02_decision_time.png", dpi=120)
print("saved comp_01_waveforms.png and comp_02_decision_time.png in docs/images")
