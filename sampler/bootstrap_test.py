"""Part 3.2b: bootstrapped sampling switch versus the transmission gate.

1. Gate drive and Ron in track mode for inputs 0 to 1.2 V: the gate should sit
   about vdd above the input (constant Vgs), so Ron stays nearly flat.
2. Track-and-hold of the same 479.5 kHz sine as in switch_test.py, FFT with
   model/metrics.py. The bootstrapped switch is simulated in 16 short segments
   with retries (the segment() function of bootstrap_corners.py), because one
   long run can stop with "timestep too small" at the gate node.
Saves docs/images/sw_03_bootstrap_ron.png and sw_04_bootstrap_fft.png.

Usage (from the project root): python3 sampler/bootstrap_test.py
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "comparator"))
sys.path.insert(0, str(ROOT / "model"))
from spice import run, CORNER_LIB          # noqa: E402
from metrics import fft_metrics            # noqa: E402
sys.path.insert(0, str(ROOT / "sampler"))
import bootstrap_corners as bc             # noqa: E402

VDD, C_DAC = 1.2, 1.62e-12
FS, N, CYCLES = 1e6, 1024, 491
FIN = CYCLES / N * FS
T_TRACK, T = 250e-9, 1e-6
RON_SPEC = 25e3
OUT = ROOT / "docs" / "images"
VINS = np.round(np.arange(0.0, 1.201, 0.05), 3)
TGATE = ("XMn a clk b 0 sg13_lv_nmos w=4u l=0.13u ng=1 m=1\n"
         "XMp a clkb b vdd sg13_lv_pmos w=8u l=0.13u ng=1 m=1\n")


def head(corner="tt", temp=27):
    return f""".lib {CORNER_LIB} mos_{corner}
.lib {str(CORNER_LIB).replace("cornerMOSlv", "cornerMOShv")} mos_{corner}
.include {ROOT / 'sampler' / 'bootstrap.spice'}
.temp {temp}
.option temp={temp}
Vdd vdd 0 {VDD}
* first 750 ns hold (Cb charges), then 250 ns track
Vclk  clk  0 pulse(0 {VDD} 750n 1n 1n {T_TRACK - 1e-9} {T})
Vclkb clkb 0 pulse({VDD} 0 750n 1n 1n {T_TRACK - 1e-9} {T})
"""


def ron_point(vin):
    """Ron at the end of one track phase: 1 mV across the closed switch."""
    net = head() + f"""
Va a 0 {vin}
Vb b a 1m
X1 clk clkb a b vdd 0 bootstrap
.control
tran 1n 995n
meas tran ib FIND i(vb) AT=990n
meas tran vg FIND v(x1.g) AT=990n
.endc
.end
"""
    m, _ = run(net, f"ron_{int(vin * 1000)}")
    return 1e-3 / abs(m["ib"]), m["vg"] - vin


def sample(kind):
    sw = "X1 clk clkb a b vdd 0 bootstrap\n" if kind == "bootstrap" else TGATE
    net = f""".lib {CORNER_LIB} mos_tt
.lib {str(CORNER_LIB).replace("cornerMOSlv", "cornerMOShv")} mos_tt
.include {ROOT / 'sampler' / 'bootstrap.spice'}
Vdd vdd 0 {VDD}
Vclk  clk  0 pulse(0 {VDD} 0 1n 1n {T_TRACK - 1e-9} {T})
Vclkb clkb 0 pulse({VDD} 0 0 1n 1n {T_TRACK - 1e-9} {T})
Vin a 0 sin({VDD / 2} {0.99 * VDD / 2} {FIN})
{sw}
Cdac b 0 {C_DAC}
.control
set wr_singlescale
set wr_vecnames
tran 1n {(N + 1) * T} 0 5n
wrdata bs_{kind}_data.txt v(b)
.endc
.end
"""
    _, d = run(net, f"bs_{kind}")
    t_read = np.arange(N) * T + T_TRACK + 700e-9
    return np.interp(t_read, d["time"], d["v(b)"])


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=4) as pool:
        tg = pool.submit(sample, "tgate")
        pts = list(pool.map(ron_point, VINS))
        segs = list(pool.map(bc.segment, [("tt", 27, k0) for k0 in range(0, N, bc.SEG)]))
        held = {"tgate": tg.result()}
    if any(sg[3] is None for sg in segs):
        sys.exit("a bootstrap segment failed with every setting, see comparator/sim")
    held["bootstrap"] = np.concatenate([sg[3] for sg in segs])
    ron = np.array([p[0] for p in pts])
    vgs = np.array([p[1] for p in pts])

    print("Bootstrapped switch, track mode (tt, 27 C):")
    for v, r, g in zip(VINS, ron, vgs):
        if abs(v * 20 - round(v * 20)) < 1e-9 and round(v * 20) % 4 == 0:
            print(f"  vin {v:4.2f} V: gate - input {g:5.3f} V, Ron {r:7.1f} Ohm")
    print(f"  Ron range {ron.min():.0f} to {ron.max():.0f} Ohm (factor {ron.max() / ron.min():.2f}), "
          f"spec {RON_SPEC / 1e3:.0f} kOhm")

    print(f"\nTrack and hold, fin {FIN / 1e3:.1f} kHz, 1 MS/s, {C_DAC * 1e12:.2f} pF:")
    res = {}
    for k in held:
        res[k] = fft_metrics(held[k], CYCLES)
        print(f"  {k:10s} SNDR {res[k]['sndr']:6.1f} dB, SFDR {res[k]['sfdr']:6.1f} dB, "
              f"ENOB {res[k]['enob']:5.2f} bit")

    fig, ax = plt.subplots(1, 2, figsize=(12, 4))
    ax[0].plot(VINS, vgs, "o-")
    ax[0].axhline(VDD, color="gray", ls=":", label="vdd")
    ax[0].set(xlabel="Input voltage (V)", ylabel="Gate minus input (V)", ylim=(0, 1.4),
              title="Bootstrap keeps the gate-source voltage nearly constant")
    ax[1].plot(VINS, ron, "o-", label="Bootstrapped switch")
    ax[1].axhline(RON_SPEC, color="red", ls=":", label="Spec 25 kOhm")
    ax[1].set(xlabel="Input voltage (V)", ylabel="Ron (Ohm)", yscale="log",
              title="On-resistance in track mode (tt, 27 C)")
    for a in ax:
        a.grid(alpha=0.3, which="both"); a.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "sw_03_bootstrap_ron.png", dpi=120)

    fig, ax = plt.subplots(figsize=(9, 4))
    for k, lab in (("tgate", "Transmission gate"), ("bootstrap", "Bootstrapped")):
        f = res[k]
        ax.plot(np.arange(len(f["spectrum_dbc"])) / N, f["spectrum_dbc"], lw=0.8,
                label=f"{lab}: SFDR {f['sfdr']:.1f} dB, ENOB {f['enob']:.2f} bit")
    ax.set(xlabel="Frequency (fraction of sample rate)", ylabel="Power (dBc)", ylim=(-140, 5),
           title="Held samples of a 479.5 kHz sine, 1.62 pF")
    ax.grid(alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "sw_04_bootstrap_fft.png", dpi=120)
    print("\nsaved sw_03_bootstrap_ron.png and sw_04_bootstrap_fft.png in docs/images")
