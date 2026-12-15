"""Part 3.1d: comparator input-referred noise, measured like on silicon.

ngspice has no transistor noise in a transient simulation, so the dominant noise
source is added by hand: the thermal noise of the two input transistors, as a
voltage source in series with each gate (density 4kT*gamma/gm, gm taken from a DC
operating point of the real IHP transistor, gamma = 1 as a conservative value).

Then the classic "probability" measurement: for each small input difference the
comparator decides 200 times; noise makes it sometimes decide wrong. The fraction
of "outp = 1" follows a Gaussian step (CDF), and its width is the input-referred
noise sigma. Spec from the error budget: <= 0.96 mV rms.

Usage: python3 comparator/noise_test.py      (about 3 to 5 minutes on 4 cores)
Saves docs/images/comp_05_noise.png.
"""
import os
from concurrent.futures import ProcessPoolExecutor
from math import erf, sqrt

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from spice import run, header, HERE, CORNER_LIB

KT = 1.380649e-23 * 300.15
GAMMA = 1.0
TCLK = 10e-9                   # 100 MHz test clock: 5 ns reset, 5 ns evaluation (v3 needs up to 1.6 ns)
DECISIONS = 200                # per input value
NT = 10e-12                    # noise source time step -> white up to 50 GHz
SHIFT = 3e-12                  # clock delay offset from the noise time grid
VCM = 0.6
VDS = np.linspace(-1.5e-3, 1.5e-3, 13)
SPEC = 0.96e-3
OUT = HERE.parent / "docs" / "images"


def input_pair_gm():
    """gm of one input transistor (2u/0.13u, v3) at the start of evaluation:
    gate at the common mode 0.6 V, source near 0 V (tail on), drain about 0.9 V."""
    net = f"""* gm of the input transistor
.lib {CORNER_LIB} mos_tt
Vd d 0 0.9
Vg g 0 {VCM}
XM1 d g 0 0 sg13_lv_nmos w=2u l=0.13u ng=1 m=1
.control
dc Vg {VCM - 5e-3} {VCM + 5e-3} 1e-3
let id = -i(vd)
let gm = deriv(id)
meas dc gm_mid FIND gm AT={VCM}
meas dc id_mid FIND id AT={VCM}
.endc
.end
"""
    meas, _ = run(net, "gm")
    return meas["gm_mid"], meas["id_mid"]


def fraction_high(args):
    vd, vn_rms, seed = args
    t_end = DECISIONS * TCLK
    net = header() + f"""
Vdd  vdd 0 1.2
* clock edges 3 ps off the 10 ps noise grid (equal break points stop ngspice)
Vclk clk 0 pulse(0 1.2 {TCLK/2 + SHIFT} 20p 20p {TCLK/2 - 20e-12} {TCLK})
Vinp inp_c 0 {VCM + vd/2}
Vinn inn_c 0 {VCM - vd/2}
* thermal noise of each input transistor, referred to its gate
Vnp inp inp_c dc 0 trnoise({vn_rms} {NT} 0 0)
Vnn inn inn_c dc 0 trnoise({vn_rms} {NT} 0 0)
X1 clk inp inn outp outn vdd 0 strongarm
Cp outp 0 10f
Cn outn 0 10f
.control
set wr_singlescale
set wr_vecnames
tran {NT} {t_end}
wrdata noise_data.txt v(outp)
.endc
.end
"""
    _, d = run(net, "noise", seed=seed)
    t, v = d["time"], d["v(outp)"]
    # read the output 50 ps before the end of every evaluation phase
    ts = (np.arange(DECISIONS) + 1) * TCLK + SHIFT - 50e-12
    return float(np.mean(np.interp(ts, t, v) > 0.6))


def gauss_cdf(x, mu, s):
    return np.array([0.5 * (1 + erf((xi - mu) / (s * sqrt(2)))) for xi in np.atleast_1d(x)])


if __name__ == "__main__":
    gm, idq = input_pair_gm()
    density = 4 * KT * GAMMA / gm                     # V^2/Hz per input transistor
    vn_rms = sqrt(density / (2 * NT))                 # rms of the white source up to 1/(2 NT)
    print(f"input transistor: Id {idq * 1e6:.0f} uA, gm {gm * 1e3:.2f} mS")
    print(f"gate noise density {sqrt(density) * 1e9:.2f} nV/sqrt(Hz), source rms {vn_rms * 1e3:.2f} mV (50 GHz)")

    jobs = max(1, (os.cpu_count() or 2) // 2)
    tasks = [(vd, vn_rms, 2000 + i) for i, vd in enumerate(VDS)]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        p = np.array(list(pool.map(fraction_high, tasks)))
    for vd, pi in zip(VDS, p):
        print(f"input {vd * 1e3:+5.2f} mV: outp = 1 in {pi * 100:5.1f} % of {DECISIONS} decisions")

    # fit the Gaussian step: least squares over a grid (no scipy needed)
    best = (1e9, 0, 0)
    for mu in np.linspace(-0.5e-3, 0.5e-3, 101):
        for s in np.linspace(0.05e-3, 2e-3, 196):
            err = np.sum((gauss_cdf(VDS, mu, s) - p) ** 2)
            if err < best[0]:
                best = (err, mu, s)
    _, mu, sigma = best
    print(f"\ninput-referred noise sigma {sigma * 1e3:.2f} mV rms (spec <= {SPEC * 1e3:.2f} mV), "
          f"centre {mu * 1e3:+.2f} mV")
    print(f"margin: sigma is {sigma / SPEC * 100:.0f} % of the spec")
    print("PASS" if sigma <= SPEC else "FAIL: noise too large")

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(VDS * 1e3, p * 100, "o", label=f"Simulation, {DECISIONS} decisions per point")
    x = np.linspace(VDS[0], VDS[-1], 300)
    ax.plot(x * 1e3, gauss_cdf(x, mu, sigma) * 100, label=f"Gaussian fit: sigma {sigma * 1e3:.2f} mV")
    ax.set(xlabel="Input difference (mV)", ylabel="Decisions outp = 1 (%)",
           title="StrongARM input-referred noise (tt, 27 C, input-pair thermal noise)")
    ax.grid(alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "comp_05_noise.png", dpi=120)
    print("saved comp_05_noise.png in docs/images")
