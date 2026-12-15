"""Part 3.1c: comparator offset with Monte Carlo (IHP mismatch models).

Each run is one "virtual chip": the IHP library mos_tt_mismatch gives every
transistor a random threshold shift (3.9 mV um / sqrt(WL) for the nmos) when
mm_ok = 1. The input difference ramps slowly from -25 mV to +25 mV (0.1 mV per
clock); the offset is the input where the comparator first decides "inp > inn".
A run that already decides "inp > inn" at the very first clock has an offset
below -25 mV: it is reported as out of range, not silently clipped.
Runs go in parallel on several CPU cores.

Usage (from the project root):
  python3 comparator/offset_mc.py                   current design (v2), 100 runs
  python3 comparator/offset_mc.py --design strongarm_v1.spice     first version
  python3 comparator/offset_mc.py --pair-only       mismatch only in the input pair
  python3 comparator/offset_mc.py --runs 200 --jobs 4
Saves docs/images/comp_04_offset_mc_<version>.png.
"""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from spice import run, header, HERE

p = argparse.ArgumentParser()
p.add_argument("--runs", type=int, default=100)
p.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
p.add_argument("--design", default="strongarm.spice")
p.add_argument("--pair-only", action="store_true", help="mismatch only in the input pair")
args = p.parse_args()

TCLK = 2e-9                     # fast 500 MHz test clock: speed does not matter for offset
CYCLES = 500
VD0, VD1 = -25e-3, 25e-3        # ramp of the input difference, 0.1 mV per clock
VCM = 0.6
SPEC_SIGMA = 4.7e-3
PELGROM = np.sqrt(2) * 3.9e-3 / np.sqrt(8 * 0.5)   # input pair only: sqrt(2) * A_VT / sqrt(WL)
OUT = HERE.parent / "docs" / "images"
T_END = CYCLES * TCLK
VERSION = next((v for v in ("v1", "v2") if v in args.design), "v3") + ("_pair_only" if args.pair_only else "")


def offset_of_run(seed):
    net = header("tt_mismatch", 27, args.design) + f"""
Vdd  vdd 0 1.2
Vclk clk 0 pulse(0 1.2 {TCLK/2} 20p 20p {TCLK/2 - 20e-12} {TCLK})
* differential ramp around the common mode
Vinp inp 0 pwl(0 {VCM + VD0/2} {T_END} {VCM + VD1/2})
Vinn inn 0 pwl(0 {VCM - VD0/2} {T_END} {VCM - VD1/2})
X1 clk inp inn outp outn vdd 0 strongarm mm_in=1 mm_rest={0 if args.pair_only else 1}
Cp outp 0 10f
Cn outn 0 10f
.control
tran 10p {T_END}
meas tran tflip WHEN v(outp)=0.6 RISE=1
.endc
.end
"""
    meas, _ = run(net, "offset_mc", seed=seed)
    if "tflip" not in meas:
        return np.inf                                   # offset above +25 mV
    k = np.floor((meas["tflip"] - TCLK / 2) / TCLK)     # the clock edge that decided
    if k <= 0:
        return -np.inf                                  # decided at once: offset below -25 mV
    t_edge = TCLK / 2 + k * TCLK
    return VD0 + (VD1 - VD0) * t_edge / T_END           # input difference needed to flip


if __name__ == "__main__":
    print(f"design {args.design} ({VERSION}), {args.runs} runs on {args.jobs} cores")
    seeds = [1000 + i for i in range(args.runs)]
    offsets = []
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for i, o in enumerate(pool.map(offset_of_run, seeds)):
            offsets.append(o)
            if (i + 1) % 10 == 0:
                f = np.array(offsets)
                print(f"{i + 1:4d} runs: sigma so far {np.std(f[np.isfinite(f)]) * 1e3:.2f} mV", flush=True)
    o = np.array(offsets)
    ok = o[np.isfinite(o)]
    out_of_range = int(np.sum(~np.isfinite(o)))
    if out_of_range:
        print(f"WARNING: {out_of_range} run(s) outside +-25 mV, not included in sigma")
    if len(ok) > 1 and np.ptp(ok) == 0:
        print("WARNING: all runs give the same offset, the random seed is not applied")

    mu, sigma = ok.mean(), ok.std(ddof=1)
    print(f"\nruns: {len(ok)} of {args.runs} flipped inside +-25 mV")
    print(f"offset mean  {mu * 1e3:+.2f} mV (ideal 0)")
    print(f"offset sigma {sigma * 1e3:.2f} mV   (spec <= {SPEC_SIGMA * 1e3:.1f} mV, "
          f"input pair alone by Pelgrom {PELGROM * 1e3:.2f} mV)")
    print(f"3 sigma      {3 * sigma * 1e3:.1f} mV   (spec <= 14 mV)")
    print(f"worst run    {np.abs(ok).max() * 1e3:.1f} mV")
    print(f"margin       sigma is {sigma / SPEC_SIGMA * 100:.0f} % of the spec")
    print("PASS" if sigma <= SPEC_SIGMA else "FAIL: offset too large")

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.hist(ok * 1e3, bins=20, density=True, alpha=0.7, label=f"{len(ok)} Monte Carlo runs")
    x = np.linspace(-20, 20, 400)
    ax.plot(x, np.exp(-0.5 * ((x - mu * 1e3) / (sigma * 1e3)) ** 2) / (sigma * 1e3 * np.sqrt(2 * np.pi)),
            label=f"Gauss fit: sigma {sigma * 1e3:.2f} mV")
    for s in (-1, 1):
        ax.axvline(s * 3 * SPEC_SIGMA * 1e3, color="red", ls=":", label="Spec 3 sigma = 14 mV" if s > 0 else None)
    ax.set(xlabel="Input-referred offset (mV)", ylabel="Probability density",
           title=f"StrongARM offset {VERSION}, IHP mismatch models (tt, 27 C)")
    ax.legend(fontsize=8); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / f"comp_04_offset_mc_{VERSION}.png", dpi=120)
    print(f"saved comp_04_offset_mc_{VERSION}.png in docs/images")
