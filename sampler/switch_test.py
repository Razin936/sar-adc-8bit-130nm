"""Part 3.2a: why a plain switch is not good enough for sampling.

Two simple switches, both in IHP SG13G2 (1.2 V devices):
  nmos  : one NMOS, gate driven 0 / 1.2 V                       (W 4u L 0.13u)
  tgate : transmission gate, NMOS + PMOS in parallel           (W 4u / 8u, L 0.13u)

1. On-resistance versus input voltage (spec from the budget: Ron <= 25 kOhm).
2. Track-and-hold of a sine near Nyquist on the full DAC capacitance (1.62 pF):
   1024 samples at 1 MS/s (250 ns track, 750 ns hold), FFT of the held voltages
   graded with model/metrics.py.
Saves docs/images/sw_01_ron.png and sw_02_sampled_fft.png.

Usage (from the project root): python3 sampler/switch_test.py   (about 2 to 4 minutes)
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
from spice import run, CORNER_LIB          # noqa: E402  (same ngspice helper as the comparator)
from metrics import fft_metrics            # noqa: E402

VDD, C_DAC = 1.2, 1.62e-12
FS, N, CYCLES = 1e6, 1024, 491             # coherent: 491 cycles in 1024 samples, fin about 480 kHz
FIN = CYCLES / N * FS
T_TRACK = 250e-9
RON_SPEC = 25e3
OUT = ROOT / "docs" / "images"

SWITCHES = {
    "nmos": "XMn a phi b 0 sg13_lv_nmos w=4u l=0.13u ng=1 m=1\n",
    "tgate": "XMn a phi b 0 sg13_lv_nmos w=4u l=0.13u ng=1 m=1\n"
             "XMp a phib b vdd sg13_lv_pmos w=8u l=0.13u ng=1 m=1\n",
}
LABEL = {"nmos": "NMOS switch (4u/0.13u)", "tgate": "Transmission gate (4u + 8u)"}


def ron_curve(kind):
    """Ron = 1 mV / current through the closed switch, with both sides near vin."""
    net = f"""* Ron of the {kind} switch
.lib {CORNER_LIB} mos_tt
Vdd vdd 0 {VDD}
Vphi phi 0 {VDD}
Vphib phib 0 0
Va a 0 0
Vb b a 1m
{SWITCHES[kind]}
.control
set wr_singlescale
set wr_vecnames
dc Va 0 {VDD - 1e-3} 10m
let ron = 1m / abs(i(vb))
wrdata ron_{kind}_data.txt ron
.endc
.end
"""
    _, d = run(net, f"ron_{kind}")
    return d["v-sweep"] if "v-sweep" in d else d[list(d)[0]], d["ron"]


def sample_sine(kind):
    t_end = (N + 1) / FS
    net = f"""* track and hold with the {kind} switch
.lib {CORNER_LIB} mos_tt
Vdd vdd 0 {VDD}
* phi high = track (250 ns), low = hold (750 ns); phib is the inverse
Vphi  phi  0 pulse(0 {VDD} 0 1n 1n {T_TRACK - 1e-9} {1 / FS})
Vphib phib 0 pulse({VDD} 0 0 1n 1n {T_TRACK - 1e-9} {1 / FS})
Vin a 0 sin({VDD / 2} {0.99 * VDD / 2} {FIN})
{SWITCHES[kind]}
Cdac b 0 {C_DAC}
.control
set wr_singlescale
set wr_vecnames
tran 1n {t_end} 0 5n
wrdata sample_{kind}_data.txt v(b)
.endc
.end
"""
    _, d = run(net, f"sample_{kind}")
    t_read = np.arange(N) / FS + T_TRACK + 700e-9          # end of each hold phase
    held = np.interp(t_read, d["time"], d["v(b)"])
    return held


if __name__ == "__main__":
    kinds = list(SWITCHES)
    with ProcessPoolExecutor(max_workers=4) as pool:
        ron = dict(zip(kinds, pool.map(ron_curve, kinds)))
        held = dict(zip(kinds, pool.map(sample_sine, kinds)))

    print("On-resistance (tt, 27 C):")
    for k in kinds:
        v, r = ron[k]
        pick = lambda x: r[np.argmin(np.abs(v - x))]
        print(f"  {LABEL[k]:30s} Ron at 0 V {pick(0) / 1e3:7.2f} k, 0.6 V {pick(0.6) / 1e3:7.2f} k, "
              f"1.0 V {pick(1.0) / 1e3:9.2f} k, max {r.max() / 1e3:9.1f} kOhm")
    print(f"\nTrack and hold, fin {FIN / 1e3:.1f} kHz, 1 MS/s, {C_DAC * 1e12:.2f} pF:")
    res = {}
    for k in kinds:
        res[k] = fft_metrics(held[k], CYCLES)
        print(f"  {LABEL[k]:30s} SNDR {res[k]['sndr']:6.1f} dB, SFDR {res[k]['sfdr']:6.1f} dB, "
              f"ENOB {res[k]['enob']:5.2f} bit, held range {held[k].min():.3f} to {held[k].max():.3f} V")

    fig, ax = plt.subplots(figsize=(8, 4))
    for k in kinds:
        v, r = ron[k]
        ax.semilogy(v, r / 1e3, label=LABEL[k])
    ax.axhline(RON_SPEC / 1e3, color="red", ls=":", label="Spec 25 kOhm")
    ax.set(xlabel="Input voltage (V)", ylabel="On-resistance (kOhm)", ylim=(0.1, 1e4),
           title="Switch on-resistance versus input (tt, 27 C)")
    ax.grid(alpha=0.3, which="both"); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "sw_01_ron.png", dpi=120)

    fig, ax = plt.subplots(1, 2, figsize=(12, 4))
    for k in kinds:
        f = res[k]
        ax[0].plot(np.arange(len(f["spectrum_dbc"])) / N, f["spectrum_dbc"], lw=0.8,
                   label=f"{LABEL[k]}: ENOB {f['enob']:.2f}")
        ax[1].plot(held[k][:60], ".-", label=LABEL[k])
    ax[0].set(xlabel="Frequency (fraction of sample rate)", ylabel="Power (dBc)", ylim=(-140, 5),
              title="FFT of the held samples")
    ax[1].set(xlabel="Sample", ylabel="Held voltage (V)", title="First 60 held samples")
    for a in ax:
        a.grid(alpha=0.3); a.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "sw_02_sampled_fft.png", dpi=120)
    print("\nsaved sw_01_ron.png and sw_02_sampled_fft.png in docs/images")
