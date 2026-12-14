"""Part 3.3c: the complete 8-bit capacitor DAC (dac/cdac.spice) at transistor level.

The DAC is tested as a block: the top plate is reset to 0 V, then the bit switches
step through codes and the top-plate voltage is read. Ideally it is
vref x code / 256. Which way the converter uses these levels (single-ended or
fully differential search) is decided in Step 4; the DAC linearity is the same.

1. All 256 codes, one 83 ns SAR cycle each (tt, 27 C), for two switch options:
   same  = every bit has the 0.5u / 1.0u switch from 3.3b (dac/cdac.spice)
   scaled = switch width scaled with the group size (minimum 0.15u / 0.3u)
   Reads each level at the end of the cycle, and the settling error 50 ns after
   the code change (the budget), in LSB. DNL and INL from the levels. Tight solver
   tolerance (reltol 1e-5), because an LSB is only 4.7 mV.
2. Superposition check: levels rebuilt from the 8 single-bit steps match the full
   sweep (the MIM capacitors are linear), so Monte Carlo can use 10 codes only.
3. Mismatch Monte Carlo: every one of the 256 unit capacitors is its own instance
   with the IHP mismatch model (cap_typ_mismatch, mm_ok=1); max |DNL| and max
   |INL| per virtual chip, compared with the spec (0.5 LSB, 1 LSB) and with the
   Python system model (95 % of chips: DNL 0.17, INL 0.12 LSB with all errors).

Saves docs/images/dac_03_cdac.png.

Usage (from the project root): python3 dac/cdac_test.py [--runs 100]
Worst corner (3.3d): python3 dac/cdac_test.py --corner ss --temp 125 --cap cap_wcs --runs 0
"""
import argparse
import re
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
VREF, NB = 1.2, 8
T = 1 / 12e6                                # one SAR cycle, 83.3 ns
T_RESET, T0 = 20e-9, 30e-9                  # reset switch opens, first code starts
T_SETTLE = 50e-9
OUT = ROOT / "docs" / "images"
SUP = [0] + [1 << k for k in range(NB)] + [255]   # codes for the superposition runs


def cdac_variant(scaled=False, expand=False):
    """dac/cdac.spice text, optionally with scaled switches and/or every unit
    capacitor as its own instance (for mismatch)."""
    text = (ROOT / "dac" / "cdac.spice").read_text()
    if scaled:
        text = re.sub(r"^XM([PN])(\d)(.*?) w=[0-9.]+u", _scale, text, flags=re.M)
    if expand:
        def units(m):
            name, a, b, n = m.group(1), m.group(2), m.group(3), int(m.group(4))
            return "\n".join(f"{name}_{i} {a} {b} cap_cmim w=2u l=2u mm_ok=1" for i in range(n))
        text = re.sub(r"^(XC\w+)\s+(\S+)\s+(\S+)\s+cap_cmim w=2u l=2u m=(\d+)", units, text, flags=re.M)
    return text


def _scale(m):
    kind, k = m.group(1), int(m.group(2))
    wn = max(0.15, round(0.5 * (1 << k) / 128, 3))
    return f"XM{kind}{k}{m.group(3)} w={wn if kind == 'N' else 2 * wn}u"


def bit_sources(codes):
    """PWL sources for the inverted bits bn0..bn7, one code per cycle from T0."""
    lines = []
    for k in range(NB):
        pts = [(0.0, VREF)]
        for i, c in enumerate(codes):
            v = 0.0 if (c >> k) & 1 else VREF
            t = T0 + i * T
            pts += [(t, pts[-1][1]), (t + 0.1e-9, v)]
        pwl = " ".join(f"{t:.10e} {v}" for t, v in pts)
        lines.append(f"Vb{k} bn{k} 0 pwl({pwl})")
    return "\n".join(lines)


def dac_run(args):
    label, codes, scaled, expand, lib, seed, corner, temp = args
    name = f"cdac_{label}_{corner}_{temp + 100}" + ("" if seed is None else f"_{seed}")
    (ROOT / "comparator" / "sim").mkdir(parents=True, exist_ok=True)
    sub = ROOT / "comparator" / "sim" / f"{name}_cdac.spice"
    sub.write_text(cdac_variant(scaled, expand))
    tstop = T0 + len(codes) * T
    net = f"""* capacitor DAC test
.lib {CORNER_LIB} mos_{corner}
.lib {CAP_LIB} {lib}
.include {sub}
.temp {temp}
.option temp={temp}
.option reltol=1e-5
Vdd vref 0 {VREF}
{bit_sources(codes)}
Vrs rs 0 pwl(0 {VREF} {T_RESET:.4e} {VREF} {T_RESET + 0.1e-9:.4e} 0)
S1 top 0 rs 0 swr
.model swr sw vt=0.6 vh=0.1 ron=10 roff=1e15
X1 top bn7 bn6 bn5 bn4 bn3 bn2 bn1 bn0 vref 0 cdac
.control
set wr_singlescale
set wr_vecnames
tran 0.2n {tstop:.4e} 0 1n
wrdata {name}_data.txt v(top)
.endc
.end
"""
    _, d = run(net, name, seed=seed)
    t, v = d["time"], d["v(top)"]
    starts = T0 + np.arange(len(codes)) * T
    level = np.interp(starts + T - 3e-9, t, v)
    early = np.interp(starts + T_SETTLE, t, v)
    return label, seed, level, early


def dnl_inl(levels):
    lsb = (levels[-1] - levels[0]) / 255
    dnl = np.diff(levels) / lsb - 1
    inl = (levels - levels[0]) / lsb - np.arange(256)
    return lsb, dnl, inl


def from_superposition(sup_levels):
    base, steps = sup_levels[0], sup_levels[1:NB + 1] - sup_levels[0]
    codes = np.arange(256)
    return base + sum(((codes >> k) & 1) * steps[k] for k in range(NB))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=100, help="Monte Carlo runs (0 = none)")
    ap.add_argument("--corner", default="tt", help="MOS corner: tt ss ff sf fs")
    ap.add_argument("--temp", type=int, default=27)
    ap.add_argument("--cap", default="cap_typ", help="capacitor corner: cap_typ cap_bcs cap_wcs")
    a = ap.parse_args()
    allc = list(range(256))
    ct = (a.corner, a.temp)
    jobs = [("same", allc, False, False, a.cap, None) + ct,
            ("scaled", allc, True, False, a.cap, None) + ct,
            ("sup", SUP, False, False, a.cap, None) + ct]
    jobs += [("mc", SUP, False, True, "cap_typ_mismatch", s) + ct for s in range(1, a.runs + 1)]
    with ProcessPoolExecutor() as ex:
        res = list(ex.map(dac_run, jobs))
    nom = {r[0]: r for r in res if r[1] is None}

    print(f"Capacitor DAC, all 256 codes, {a.corner} {a.temp} C, {a.cap}, one 83 ns cycle per code:")
    for lab in ("same", "scaled"):
        _, _, lev, early = nom[lab]
        lsb, dnl, inl = dnl_inl(lev)
        err = np.abs(early - lev) / lsb
        print(f"  {lab:6s} switches: full scale {lev[-1] - lev[0]:.4f} V (ideal {VREF * 255 / 256:.4f}), "
              f"LSB {lsb * 1e3:.3f} mV, max |DNL| {np.abs(dnl).max():.4f}, max |INL| {np.abs(inl).max():.4f} LSB, "
              f"settling error at 50 ns: max {err.max():.4f} LSB (code {int(err.argmax())})")
    lev_full = nom["same"][2]
    lsb = (lev_full[-1] - lev_full[0]) / 255
    rebuilt = from_superposition(nom["sup"][2])
    print(f"\nSuperposition check: levels from 8 single-bit steps differ from the full sweep by "
          f"at most {np.abs(rebuilt - lev_full).max() / lsb:.4f} LSB")

    mc = [r for r in res if r[0] == "mc"]
    if not mc:
        return
    dmax, imax = [], []
    for _, _, lev, _ in mc:
        _, dnl, inl = dnl_inl(from_superposition(lev))
        dmax.append(np.abs(dnl).max()); imax.append(np.abs(inl).max())
    dmax, imax = np.array(dmax), np.array(imax)
    print(f"\nMismatch Monte Carlo, {len(mc)} virtual chips, every unit cap its own random draw:")
    print(f"  max |DNL|: median {np.median(dmax):.3f}, 95 % {np.percentile(dmax, 95):.3f}, "
          f"worst {dmax.max():.3f} LSB (spec 0.5)")
    print(f"  max |INL|: median {np.median(imax):.3f}, 95 % {np.percentile(imax, 95):.3f}, "
          f"worst {imax.max():.3f} LSB (spec 1.0)")
    print("  Python model (Step 1, all errors at their limits, 95 %): DNL 0.17, INL 0.12 LSB")
    if dmax.max() < 1e-4:
        print("WARNING: no spread, the mismatch model did not switch on")

    fig, ax = plt.subplots(1, 3, figsize=(16, 4))
    for lab, st in (("same", "-"), ("scaled", "--")):
        _, _, lev, early = nom[lab]
        l, _, _ = dnl_inl(lev)
        ax[0].plot(np.abs(early - lev) / l, st, lw=0.8, label=f"{lab} switches")
    ax[0].set(xlabel="Code", ylabel="Error 50 ns after the change (LSB)", yscale="log",
              title="Settling within one SAR cycle (tt, 27 C)")
    ax[0].axhline(0.5, color="r", ls=":", label="0.5 LSB")
    ax[0].legend(fontsize=8)
    _, dnl, inl = dnl_inl(from_superposition(mc[0][2]))
    ax[1].plot(np.arange(1, 256), dnl, lw=0.8, label="DNL")
    ax[1].plot(np.arange(256), inl, lw=0.8, label="INL")
    ax[1].set(xlabel="Code", ylabel="LSB", title="One virtual chip with capacitor mismatch")
    ax[1].legend(fontsize=8)
    ax[2].hist(dmax, bins=20, alpha=0.7, label="max |DNL|")
    ax[2].hist(imax, bins=20, alpha=0.7, label="max |INL|")
    ax[2].axvline(0.5, color="r", ls=":", label="DNL spec 0.5 LSB")
    ax[2].set(xlabel="LSB", ylabel="Chips", title=f"Mismatch, {len(mc)} chips")
    ax[2].legend(fontsize=8)
    for x in ax:
        x.grid(alpha=0.3, which="both")
    fig.tight_layout(); fig.savefig(OUT / "dac_03_cdac.png", dpi=120)
    print("\nsaved dac_03_cdac.png in docs/images")


if __name__ == "__main__":
    main()
