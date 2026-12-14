"""Part 3.3a: the unit capacitor of the DAC, the IHP MIM capacitor cap_cmim.

The budget (model/budget.py) chose a 2 x 2 um MIM unit with Cu = 6.32 fF and an
assumed matching of 1 % um (sigma 0.5 % for 4 um2). Here the real IHP model is
measured in ngspice:

1. Value: AC current at 1 MHz through the capacitor, C = |I| / (2 pi f), for the
   capacitor corners cap_typ / cap_bcs / cap_wcs and -40 / 27 / 125 C, compared
   with the hand formula 1.5 fF/um2 x area + 0.04 fF/um x perimeter.
2. Size sweep 1 to 8 um: measured versus formula.
3. Mismatch: Monte Carlo with cap_typ_mismatch (mm_ok=1), one virtual capacitor
   per seed, sigma in % against the 0.5 % assumed in the budget.

Saves docs/images/dac_01_unit_cap.png.

Usage (from the project root): python3 dac/unit_cap.py [--runs 200]
"""
import argparse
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

CAP_LIB = Path(str(CORNER_LIB).replace("cornerMOSlv", "cornerCAP"))
CU_BUDGET = 6.32e-15
SIGMA_BUDGET = 0.5                          # %, from 1 % um / sqrt(4 um2)
F = 1e6
OUT = ROOT / "docs" / "images"


def formula(side_um, corner="typ"):
    k = {"typ": 1.0, "bcs": 0.9, "wcs": 1.1}[corner]
    return k * 1.5e-15 * side_um ** 2 + 40e-18 * 4 * side_um


def measure(args):
    """Capacitance of one cap_cmim, side x side um."""
    side, lib, temp, seed = args
    mm = " mm_ok=1" if "mismatch" in lib else ""
    net = f"""* unit capacitor
.lib {CAP_LIB} {lib}
.temp {temp}
.option temp={temp}
Vac a 0 dc 0 ac 1
Vm a b 0
XC1 b 0 cap_cmim w={side}u l={side}u{mm}
.control
ac lin 1 {F} {F}
let cmeas = mag(i(vm)) / (2 * pi * {F})
print cmeas
.endc
.end
"""
    tag = f"cap_{lib}_{side}u_{temp + 100}" + ("" if seed is None else f"_{seed}")
    meas, _ = run(net, tag, seed=seed)
    return args, meas["cmeas"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=200, help="Monte Carlo runs")
    a = ap.parse_args()

    corner_jobs = [(2, f"cap_{c}", t, None) for c in ("typ", "bcs", "wcs") for t in (-40, 27, 125)]
    sides = [1, 2, 3, 4, 6, 8]
    size_jobs = [(s, "cap_typ", 27, None) for s in sides]
    mc_jobs = [(2, "cap_typ_mismatch", 27, seed) for seed in range(1, a.runs + 1)]
    with ProcessPoolExecutor() as ex:
        res = dict(ex.map(measure, corner_jobs + size_jobs + mc_jobs))

    print("Unit capacitor cap_cmim 2 x 2 um (fF):")
    print("corner | -40 C  | 27 C   | 125 C  | formula")
    for c in ("typ", "bcs", "wcs"):
        vals = [res[(2, f"cap_{c}", t, None)] * 1e15 for t in (-40, 27, 125)]
        print(f"  {c}  | " + " | ".join(f"{v:6.3f}" for v in vals) + f" | {formula(2, c) * 1e15:6.3f}")
    cu = res[(2, "cap_typ", 27, None)]
    print(f"typ 27 C: {cu * 1e15:.3f} fF, budget {CU_BUDGET * 1e15:.2f} fF "
          f"({100 * (cu / CU_BUDGET - 1):+.2f} %)")

    print("\nSize sweep (typ, 27 C):")
    meas_s = np.array([res[(s, "cap_typ", 27, None)] for s in sides])
    for s, m in zip(sides, meas_s):
        print(f"  {s} x {s} um: {m * 1e15:8.3f} fF, formula {formula(s) * 1e15:8.3f} fF "
              f"({100 * (m / formula(s) - 1):+.2f} %)")

    mc = np.array([res[j] for j in mc_jobs])
    sig = 100 * mc.std(ddof=1) / mc.mean()
    print(f"\nMismatch, {a.runs} Monte Carlo runs (cap_typ_mismatch, 2 x 2 um): "
          f"mean {mc.mean() * 1e15:.3f} fF, sigma {sig:.3f} % (budget assumed {SIGMA_BUDGET} %)")
    if sig < 1e-6:
        print("WARNING: no spread at all, the mismatch model did not switch on (check mm_ok)")

    fig, ax = plt.subplots(1, 2, figsize=(12, 4))
    xs = np.linspace(1, 8, 50)
    ax[0].plot(xs, formula(xs) * 1e15, "-", label="formula 1.5 fF/um2 area + 0.04 fF/um perimeter")
    ax[0].plot(sides, meas_s * 1e15, "o", label="ngspice, IHP cap_cmim (typ, 27 C)")
    ax[0].plot([2], [cu * 1e15], "r*", ms=14, label=f"unit cap 2 x 2 um: {cu * 1e15:.2f} fF")
    ax[0].set(xlabel="Side length (um)", ylabel="Capacitance (fF)", title="MIM capacitor value")
    ax[1].hist((mc / mc.mean() - 1) * 100, bins=25, color="tab:blue", alpha=0.8)
    ax[1].set(xlabel="Deviation from mean (%)", ylabel="Runs",
              title=f"Unit cap mismatch: sigma {sig:.2f} % ({a.runs} runs, budget {SIGMA_BUDGET} %)")
    for x in ax:
        x.grid(alpha=0.3)
    ax[0].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "dac_01_unit_cap.png", dpi=120)
    print("\nsaved dac_01_unit_cap.png in docs/images")


if __name__ == "__main__":
    main()
