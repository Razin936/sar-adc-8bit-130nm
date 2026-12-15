"""Step 4.6: code-by-code correlation of the three descriptions of the same ADC.

  transistor level  saved codes of 4.5 (top/results/sine_tt_27.npz, ramp_tt_27.npz)
  Python model      model/diff_sar.py, differential, with top-plate parasitic
  SystemVerilog     rtl/sar_adc_top.sv (your SAR logic + real-number model), run
                    with Icarus Verilog through rtl/tb_correlation.sv

The two models get exactly the inputs the transistor-level ADC sampled. The only
analog parameter they need is the top-plate parasitic (gain): it is fitted once,
on the ramp, by choosing the value that gives the fewest code differences, and
then used unchanged for the sine. For the fast sine a second parameter matters:
the real switches open a little later than the clock edge (aperture delay), and
near Nyquist the input moves about 1 LSB in 3 ns. That delay is fitted on the sine
(it only shifts the phase, it is not an error of the converter).
The SystemVerilog model is single-ended, so it
gets the equivalent input vin = (vd x (1 + Cpar/Ctot) + vref) / 2 (model/diff_sar.py).

Saves docs/images/adc_04_correlation.png.

Usage (from the project root): python3 top/correlation.py
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "model"))
from diff_sar import DiffSarAdc            # noqa: E402

RES, RTL, OUT = ROOT / "top" / "results", ROOT / "rtl", ROOT / "docs" / "images"
VDD, VCM, T = 1.2, 0.6, 1e-6
C_TOT = 256 * 6.32e-15


def inputs(delay=0.0):
    s = np.load(RES / "sine_tt_27.npz")
    r = np.load(RES / "ramp_tt_27.npz")
    n = len(s["codes"])
    vd_sine = float(s["amp"]) * VDD * np.sin(2 * np.pi * float(s["fin"]) * (np.arange(n) * T + delay))
    step = 2 * VDD / 256 / int(r["hits"])
    vd_ramp = -float(r["v_ramp"]) + np.arange(len(r["codes"])) * step
    return {"sine": (vd_sine, s["codes"]), "ramp": (vd_ramp, r["codes"])}


def python_codes(vd, c_par):
    m = DiffSarAdc(c_par=c_par)
    return np.array([m.convert(VCM + v / 2, VCM - v / 2) for v in vd])


def sv_codes(vd, c_par, name):
    work = ROOT / "rtl" / "corr"
    work.mkdir(exist_ok=True)
    vin = (vd * (1 + c_par / C_TOT) + VDD) / 2
    (work / f"{name}_vin.txt").write_text("\n".join(f"{v:.9f}" for v in vin) + "\n")
    vvp = work / "tb_correlation.vvp"
    if not vvp.exists():
        src = [RTL / f for f in ("sar_logic.v", "sar_analog_rnm.sv", "sar_adc_top.sv", "tb_correlation.sv")]
        subprocess.run(["iverilog", "-g2012", "-o", str(vvp)] + [str(f) for f in src], check=True)
    subprocess.run(["vvp", "-n", str(vvp), f"+vin={work / (name + '_vin.txt')}",
                    f"+out={work / (name + '_codes.txt')}"], check=True, capture_output=True)
    return np.loadtxt(work / f"{name}_codes.txt", dtype=int)


def compare(a, b):
    d = a - b
    return int(np.sum(d != 0)), int(np.abs(d).max())


def main():
    data = inputs()
    vd_r, c_r = data["ramp"]
    # fit the top-plate parasitic on the ramp: fewest differences to the Python model
    scan = np.arange(0, 30.5, 0.5) * 1e-15
    diffs = [compare(python_codes(vd_r, c), c_r)[0] for c in scan]
    c_fit = float(scan[int(np.argmin(diffs))])
    print(f"top-plate parasitic fitted on the ramp: {c_fit * 1e15:.1f} fF per side "
          f"(4.4 estimate from 6 points: 10.6 fF)")
    c_sine = data["sine"][1]
    delays = np.arange(0, 4.05, 0.1) * 1e-9
    ddiff = [compare(python_codes(inputs(dl)["sine"][0], c_fit), c_sine)[0] for dl in delays]
    d_fit = float(delays[int(np.argmin(ddiff))])
    print(f"aperture delay fitted on the sine: {d_fit * 1e9:.1f} ns "
          f"(sine codes that differ: {ddiff[0]} without, {min(ddiff)} with it)\n")
    data["sine"] = (inputs(d_fit)["sine"][0], c_sine)

    print("test  | samples | transistor vs Python | transistor vs SystemVerilog | Python vs SystemVerilog")
    rows = {}
    for name, (vd, c_t) in data.items():
        c_p = python_codes(vd, c_fit)
        c_s = sv_codes(vd, c_fit, name)
        tp, ts, ps = compare(c_t, c_p), compare(c_t, c_s), compare(c_p, c_s)
        rows[name] = (vd, c_t, c_p)
        print(f"{name:5s} | {len(vd):7d} | {tp[0]:4d} differ, max {tp[1]} LSB  | "
              f"{ts[0]:4d} differ, max {ts[1]} LSB         | {ps[0]:4d} differ, max {ps[1]} LSB")
    total = sum(len(v[0]) for v in data.values())
    same = sum(int(np.sum(rows[k][1] == rows[k][2])) for k in rows)
    print(f"\ntransistor level and Python model agree on {same} of {total} codes "
          f"({100 * same / total:.2f} %)")

    fig, ax = plt.subplots(1, 3, figsize=(16, 4))
    ax[0].plot(scan * 1e15, diffs, "o-", ms=3)
    ax[0].axvline(c_fit * 1e15, color="r", ls=":")
    ax[0].set(xlabel="Top-plate parasitic in the model (fF)", ylabel="Ramp codes that differ",
              title=f"Gain fit: {c_fit * 1e15:.1f} fF per side")
    for k, (name, (vd, c_t, c_p)) in enumerate(rows.items(), start=1):
        d = c_t - c_p
        ax[k].plot(np.arange(len(d)), d, ".", ms=3)
        ax[k].set(xlabel="Sample", ylabel="Transistor minus model (LSB)", ylim=(-2.5, 2.5),
                  title=f"{name}: {int(np.sum(d != 0))} of {len(d)} codes differ")
    for a in ax:
        a.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "adc_04_correlation.png", dpi=120)
    print("saved adc_04_correlation.png in docs/images")


if __name__ == "__main__":
    main()
