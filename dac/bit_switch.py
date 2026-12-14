"""Part 3.3b: the DAC bit switch, an inverter that drives the bottom plate of a
capacitor group to vref (1.2 V) or vss.

The hardest case is the MSB group: 128 unit MIM caps (128 x 6.32 fF = 809 fF).
In every 83 ns SAR cycle the budget gives the DAC 50 ns to settle to half an LSB
of the full swing (1.2 V / 512 = 2.34 mV), so the switch Ron must stay below
about 10 kOhm. The load here is conservative: the top plate is tied to ground,
so the switch charges the whole 809 fF (in the real DAC it sees this in series
with the rest of the array, which is less).

1. Size sweep: NMOS W 0.15 to 2 um (PMOS twice as wide, both L 0.13 um), every
   size in 5 corners x 3 temperatures. Settling time = time after the input edge
   until the bottom plate stays within 2.34 mV of its final value, for the
   falling (to vss) and the rising (to vref) edge.
2. Picks the smallest size whose worst corner settles within 25 ns (half of the
   50 ns budget, margin for wiring and the real top-plate load).

Saves docs/images/dac_02_bit_switch.png.

Usage (from the project root): python3 dac/bit_switch.py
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

CAP_LIB = Path(str(CORNER_LIB).replace("cornerMOSlv", "cornerCAP"))
VREF = 1.2
ERR = VREF / 512                            # half an LSB, 2.34 mV
N_UNITS = 128                               # MSB group
T_FALL, T_RISE = 5e-9, 50.1e-9              # input edges (inverter: output falls first)
BUDGET, TARGET = 50e-9, 25e-9
WS = [0.15, 0.3, 0.5, 1.0, 2.0]
CORNERS = ["tt", "ss", "ff", "sf", "fs"]
TEMPS = [-40, 27, 125]
OUT = ROOT / "docs" / "images"


def settle(t, v, t0, t1, final):
    """Time after t0 until v stays within ERR of final up to t1 (nan if never)."""
    m = (t >= t0) & (t < t1)
    t, v = t[m], v[m]
    bad = np.nonzero(np.abs(v - final) > ERR)[0]
    if len(bad) == 0:
        return 0.0
    if bad[-1] == len(t) - 1:
        return np.nan
    return t[bad[-1] + 1] - t0


def sim(args):
    w, corner, temp = args
    caps = "\n".join(f"XC{i} bp 0 cap_cmim w=2u l=2u" for i in range(N_UNITS))
    name = f"bs_{int(w * 1000)}n_{corner}_{temp + 100}"
    net = f"""* DAC bit switch driving the MSB group
.lib {CORNER_LIB} mos_{corner}
.lib {CAP_LIB} cap_typ
.temp {temp}
.option temp={temp}
Vdd vref 0 {VREF}
Vin in 0 pulse(0 {VREF} {T_FALL} 0.1n 0.1n {T_RISE - T_FALL - 0.1e-9} 100n)
XMP bp in vref vref sg13_lv_pmos w={2 * w}u l=0.13u ng=1 m=1
XMN bp in 0 0 sg13_lv_nmos w={w}u l=0.13u ng=1 m=1
{caps}
.control
set wr_singlescale
set wr_vecnames
tran 10p 95n 0 20p
wrdata {name}_data.txt v(bp)
.endc
.end
"""
    _, d = run(net, name)
    t, v = d["time"], d["v(bp)"]
    return args, (settle(t, v, T_FALL, T_RISE, 0.0), settle(t, v, T_RISE, 95e-9, VREF), t, v)


def main():
    jobs = [(w, c, t) for w in WS for c in CORNERS for t in TEMPS]
    with ProcessPoolExecutor() as ex:
        res = dict(ex.map(sim, jobs))

    print(f"Bit switch driving the MSB group ({N_UNITS} x 6.32 fF = {N_UNITS * 6.32:.0f} fF), "
          f"settling to {ERR * 1e3:.2f} mV (0.5 LSB):")
    print("NMOS / PMOS W  | tt 27 C fall / rise | worst corner fall / rise         | Ron est.")
    best, rows = None, []
    for w in WS:
        tt = res[(w, "tt", 27)]
        worst_f = max(((res[(w, c, t)][0], c, t) for c in CORNERS for t in TEMPS), key=lambda x: np.nan_to_num(x[0], nan=1.0))
        worst_r = max(((res[(w, c, t)][1], c, t) for c in CORNERS for t in TEMPS), key=lambda x: np.nan_to_num(x[0], nan=1.0))
        worst = max(worst_f[0], worst_r[0])
        ron = worst / np.log(VREF / ERR) / (N_UNITS * 6.32e-15)
        rows.append((w, tt[0], tt[1], worst_f[0], worst_r[0]))
        ok = worst <= TARGET
        if ok and best is None:
            best = w
        print(f"  {w:4.2f}u / {2 * w:4.2f}u | {tt[0] * 1e9:6.2f} / {tt[1] * 1e9:6.2f} ns  "
              f"| {worst_f[0] * 1e9:6.2f} ns ({worst_f[1]} {worst_f[2]} C) / "
              f"{worst_r[0] * 1e9:6.2f} ns ({worst_r[1]} {worst_r[2]} C) | {ron / 1e3:5.2f} kOhm"
              + ("  ok" if ok else ""))
    print(f"\nbudget {BUDGET * 1e9:.0f} ns, target {TARGET * 1e9:.0f} ns (worst corner)")
    print(f"suggested MSB switch: NMOS {best}u / PMOS {2 * best}u, L 0.13u" if best
          else "no size meets the target")

    fig, ax = plt.subplots(1, 2, figsize=(12, 4))
    r = np.array(rows)
    ax[0].plot(r[:, 0], r[:, 1] * 1e9, "o-", label="fall, tt 27 C")
    ax[0].plot(r[:, 0], r[:, 2] * 1e9, "s-", label="rise, tt 27 C")
    ax[0].plot(r[:, 0], r[:, 3] * 1e9, "o--", label="fall, worst corner")
    ax[0].plot(r[:, 0], r[:, 4] * 1e9, "s--", label="rise, worst corner")
    ax[0].axhline(BUDGET * 1e9, color="r", ls=":", label="budget 50 ns")
    ax[0].axhline(TARGET * 1e9, color="orange", ls=":", label="target 25 ns")
    ax[0].set(xlabel="NMOS width (um), PMOS = 2 x", ylabel="Settling to 0.5 LSB (ns)",
              xscale="log", yscale="log", title=f"MSB bit switch, load {N_UNITS * 6.32:.0f} fF")
    w = best or WS[-1]
    for c, t, st in (("tt", 27, "-"), ("ss", -40, "--"), ("ff", 125, ":")):
        _, _, tt_, vv = res[(w, c, t)]
        ax[1].plot(tt_ * 1e9, vv, st, label=f"{c} {t} C")
    ax[1].set(xlabel="Time (ns)", ylabel="Bottom plate (V)",
              title=f"Waveform, NMOS {w}u / PMOS {2 * w}u")
    for a in ax:
        a.grid(alpha=0.3, which="both"); a.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "dac_02_bit_switch.png", dpi=120)
    print("saved dac_02_bit_switch.png in docs/images")


if __name__ == "__main__":
    main()
