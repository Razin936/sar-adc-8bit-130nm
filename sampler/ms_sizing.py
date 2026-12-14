"""Part 3.2d: size the main sampling switch MS (Ron against hold leakage).

The v2 corner run showed the trade-off: a bigger MS lowers Ron but leaks the
held charge away at 125 C and injects more charge when it opens. This script
looks at MS alone, without the rest of the bootstrap circuit, so it is quick
and has no convergence trouble:

1. Hold leakage at 125 C (ff and tt): gate 0 V, held side 1.2 V, input 0 V
   (the worst case). Turned into a droop bound over the 700 ns hold on 1.62 pF,
   in LSB (4.69 mV).
2. Ron in track at tt 27 C and ss -40 C, gate = input + 1.1 V (the bootstrap
   level measured in 3.2b), input 0 to 1.2 V.
3. Tracking limit: Ron changes with the input (body effect), so the delay
   Ron x C changes with the input. For the 479.5 kHz full-scale sine this
   gives distortion; the script turns Ron(vin) into the SNDR this alone allows.
4. Charge injection proxy: gate area W x L relative to v1 (4u x 0.13u).

Two device types:
  lv = sg13_lv_nmos (thin oxide, 1.2 V): low Ron, but leaks at 125 C, and the
       first run showed leakage RISES with L in this PDK (shortest L is best).
  hv = sg13_hv_nmos (thick oxide, 3.3 V, min L 0.45 um): higher threshold, so far
       less leakage, and the thick oxide also removes the gate overstress (the
       bootstrapped gate reaches about 2.3 V).

Targets: droop bound <= 0.5 LSB at ff 125 C (worst case: full 1.2 V across the
off switch), tracking SNDR >= 62 dB, gate area at most 4 x v1 (v2 had 4 x and
still gave above 11 bit at -40 C). For hv the area number overstates the
charge a little, because its thicker oxide has less capacitance per area.

Saves docs/images/sw_06_ms_sizing.png.

Usage (from the project root): python3 sampler/ms_sizing.py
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
from spice import run, CORNER_LIB          # noqa: E402

VDD, C_DAC = 1.2, 1.62e-12
LSB = VDD / 256
T_HOLD = 700e-9
FIN = 491 / 1024 * 1e6
VBOOST = 1.1
SIZES = [("lv", w, l) for w in (1, 2, 4, 8) for l in (0.13, 0.18, 0.26)] + \
        [("hv", w, l) for w in (2, 4, 8, 16) for l in (0.45, 0.6)]
DROOP_MAX, SNDR_MIN, AREA_MAX = 0.5, 62.0, 4.0
HV_LIB = Path(str(CORNER_LIB).replace("cornerMOSlv", "cornerMOShv"))
OUT = ROOT / "docs" / "images"


def tag(dev, w, l):
    return f"ms_{dev}_{w}u_{int(round(l * 1000))}n"


def head(corner, temp):
    return f""".lib {CORNER_LIB} mos_{corner}
.lib {HV_LIB} mos_{corner}
.temp {temp}
.option temp={temp}
"""


def leak(args):
    dev, w, l, corner = args
    net = head(corner, 125) + f"""
Vd held 0 {VDD}
Vs in 0 0
XMS held 0 in 0 sg13_{dev}_nmos w={w}u l={l}u ng=1 m=1
.control
op
let ileak = -i(vd)
print ileak
.endc
.end
"""
    meas, _ = run(net, f"{tag(dev, w, l)}_leak_{corner}")
    return (dev, w, l, corner), meas["ileak"]


def ron(args):
    dev, w, l, corner, temp = args
    name = f"{tag(dev, w, l)}_ron_{corner}_{temp + 100}"
    net = head(corner, temp) + f"""
Va a 0 0
Vg g a {VBOOST}
Vb b a 1m
XMS a g b 0 sg13_{dev}_nmos w={w}u l={l}u ng=1 m=1
.control
set wr_singlescale
set wr_vecnames
dc Va 0 {VDD} 0.025
let ib = -i(vb)
wrdata {name}_data.txt ib
.endc
.end
"""
    _, d = run(net, name)
    vin = d[list(d)[0]]
    return (dev, w, l, corner), (vin, 1e-3 / np.abs(d["ib"]))


def tracking_sndr(vin_grid, r):
    """SNDR allowed by the input-dependent delay Ron(vin) x C for the full-scale
    sine: error = slope x delay, minus the part that is only a constant delay."""
    t = np.arange(4096) / 4096 / FIN
    wt = 2 * np.pi * FIN * t
    x = VDD / 2 + VDD / 2 * np.sin(wt)
    tau = np.interp(x, vin_grid, r) * C_DAC
    err = -VDD / 2 * 2 * np.pi * FIN * np.cos(wt) * tau
    basis = np.column_stack([np.ones_like(wt), np.sin(wt), np.cos(wt)])
    resid = err - basis @ np.linalg.lstsq(basis, err, rcond=None)[0]
    return 20 * np.log10((VDD / 2 / np.sqrt(2)) / np.sqrt(np.mean(resid ** 2)))


def main():
    leak_jobs = [(d, w, l, c) for d, w, l in SIZES for c in ("ff", "tt")]
    ron_jobs = [(d, w, l, c, t) for d, w, l in SIZES for c, t in (("tt", 27), ("ss", -40))]
    with ProcessPoolExecutor() as ex:
        leaks = dict(ex.map(leak, leak_jobs))
        rons = dict(ex.map(ron, ron_jobs))

    rows = []
    print("MS size       | leak ff 125 C | droop bound ff/tt 125 C | Ron tt 27 C   | Ron ss -40 C  "
          "| track SNDR | WL vs v1 | verdict")
    for dev, w, l in SIZES:
        k = (dev, w, l)
        droop_ff = leaks[k + ("ff",)] * T_HOLD / C_DAC / LSB
        droop_tt = leaks[k + ("tt",)] * T_HOLD / C_DAC / LSB
        v_tt, r_tt = rons[k + ("tt",)]
        v_ss, r_ss = rons[k + ("ss",)]
        sndr = min(tracking_sndr(v_tt, r_tt), tracking_sndr(v_ss, r_ss))
        wl = w * l / (4 * 0.13)
        ok = droop_ff <= DROOP_MAX and sndr >= SNDR_MIN and wl <= AREA_MAX
        rows.append((dev, w, l, droop_ff, sndr, wl, ok))
        print(f"{dev} {w:2d}u/{l:4.2f}u | {leaks[k + ('ff',)] * 1e9:9.3f} nA | {droop_ff:7.2f} / {droop_tt:6.2f} LSB"
              f"      | {r_tt.min():5.0f}-{r_tt.max():5.0f} | {r_ss.min():5.0f}-{r_ss.max():5.0f} "
              f"| {sndr:6.1f} dB  | {wl:5.2f}    | {'PASS' if ok else '-'}")
    print(f"\ntargets: droop bound <= {DROOP_MAX} LSB at ff 125 C, tracking SNDR >= {SNDR_MIN} dB "
          f"(worst of tt 27 C, ss -40 C), gate area at most {AREA_MAX} x v1")
    good = [r for r in rows if r[6]]
    if good:
        best = max(good, key=lambda r: r[4])
        print(f"suggested MS: {best[0]} {best[1]}u/{best[2]}u (droop {best[3]:.2f} LSB, "
              f"SNDR {best[4]:.1f} dB, gate area {best[5]:.2f} x v1)")
    else:
        print("no size meets all targets: see the plot for the closest ones")

    fig, ax = plt.subplots(figsize=(8, 5))
    for dev, l in sorted({(r[0], r[2]) for r in rows}):
        pts = [r for r in rows if r[0] == dev and r[2] == l]
        ax.plot([r[4] for r in pts], [r[3] for r in pts], "o-" if dev == "lv" else "s--",
                label=f"{dev}, L = {l} um")
        for r in pts:
            ax.annotate(f"{r[1]}u", (r[4], r[3]), fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax.axhline(DROOP_MAX, color="r", ls="--", lw=1)
    ax.axvline(SNDR_MIN, color="r", ls="--", lw=1)
    ax.set(xlabel="tracking SNDR limit from Ron(vin) (dB)", yscale="log",
           ylabel="hold droop bound at ff 125 C (LSB)",
           title="Main switch sizing: good region is lower right (labels = W)")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "sw_06_ms_sizing.png", dpi=120)
    print("saved sw_06_ms_sizing.png in docs/images")


if __name__ == "__main__":
    main()
