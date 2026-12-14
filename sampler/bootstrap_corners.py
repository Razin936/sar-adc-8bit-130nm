"""Part 3.2d: bootstrapped switch over corners, and the overstress check.

For 5 process corners x 3 temperatures: track-and-hold of the 479.5 kHz sine
(1024 samples, 1.62 pF), ENOB with model/metrics.py. From the same simulations,
every transistor's terminal voltages are checked:
  oxide   = max |gate-source|, |gate-drain|: IHP process spec limit VGS <= 1.65 V
            (thin oxide, at 125 C)
  ds      = max |drain-source|: the spec gives no number; 1.32 V (vdd + 10 %) is
            used as a conservative design guideline
  where   = when in the 1 us cycle the maximum happens (track start / track end /
            during track / during hold)
Gate-body is shown for information (in the main switch it reaches 2 x vdd in
track, accepted in bootstrapped switches because the conducting channel shields
the oxide). Hold droop = change of the held voltage from 10 ns to 700 ns after
the switch opens (leakage), worst sample, in LSB (4.69 mV).

  python3 sampler/bootstrap_corners.py                     current design
  python3 sampler/bootstrap_corners.py bootstrap_v1.spice  version 1

Simulator robustness: with the IHP PSP models, one long 1 ms run sometimes stops
with "timestep too small" at the gate node on a clock edge, at a random cycle,
and no single option fixed every corner (sampler/bootstrap_debug.py). So each
corner is simulated in 16 segments of 64 samples; a segment that stops is
retried with other convergence options. Each segment starts in hold, and the
sine phase continues from segment to segment, so the samples are the same as
in one long run.

Usage (from the project root):
  python3 sampler/bootstrap_corners.py 2>&1 | grep -v -E "Reference value|^\\s*$"
Saves docs/images/sw_05_bootstrap_corners_<version>.png.
"""
import os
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
sys.path.insert(0, str(ROOT / "model"))
from spice import run, CORNER_LIB          # noqa: E402
from metrics import fft_metrics            # noqa: E402

VDD, C_DAC = 1.2, 1.62e-12
FS, N, CYCLES = 1e6, 1024, 491
FIN = CYCLES / N * FS
T_TRACK, T = 250e-9, 1e-6
SEG = 64                                    # samples per segment
# oxide limits from the IHP process spec: thin oxide VGS <= 1.65 V (2.1), thick
# oxide VGS <= 3.3 V (2.4); drain-source has no spec number, 1.32 V is a guideline
OXIDE_LIMIT = {"lv": 1.65, "hv": 3.3}
DS_LIMIT = {"lv": 1.32, "hv": 3.6}
LSB = VDD / 256
DESIGN = sys.argv[1] if len(sys.argv) > 1 else "bootstrap.spice"
HV_LIB = Path(str(CORNER_LIB).replace("cornerMOSlv", "cornerMOShv"))
NETLIST = (ROOT / "sampler" / DESIGN).read_text()
_ver = re.search(r"version\s+(\w+)", NETLIST, re.I)
VERSION = "v" + _ver.group(1) if _ver else Path(DESIGN).stem
CORNERS = ["tt", "ss", "ff", "sf", "fs"]
TEMPS = [-40, 27, 125]
OUT = ROOT / "docs" / "images"
RETRY = [("", "5n"), (".option itl4=100 reltol=1e-4", "5n"), (".option klu itl4=100", "5n"),
         (".option itl4=100 cshunt=1e-17", "5n"), (".option itl4=100", "0.5n")]

NODES = {"in": "a", "out": "b", "g": "x1.g", "top": "x1.top", "bot": "x1.bot", "n": "x1.n",
         "mid": "x1.mid", "clk": "clk", "clkb": "clkb", "vdd": "vdd", "vss": None}
# transistors are read from the netlist itself: name -> (d, g, s, b), and lv/hv
PORT = {"in": "in", "out": "out", "vdd": "vdd", "vss": "vss", "clk": "clk", "clkb": "clkb"}
DEVICES, KIND = {}, {}
for m in re.finditer(r"^X(M\w+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+sg13_(lv|hv)_", NETLIST, re.M):
    name = "MS" if m.group(1) == "MS" else m.group(1)
    DEVICES[name] = tuple(m.group(i) for i in range(2, 6))
    KIND[name] = m.group(6)


def phase_name(t):
    p = t % T
    if p < 10e-9:
        return "track start"
    if T_TRACK <= p < T_TRACK + 10e-9:
        return "track end"
    return "during track" if p < T_TRACK else "during hold"


def segment(args):
    """Samples k0 .. k0+SEG-1 of the sine in one short simulation, with retries."""
    corner, temp, k0 = args
    phase = (360.0 * FIN * k0 * T) % 360.0          # continue the sine where the last segment ended
    probes = " ".join(f"v({n})" for n in NODES.values() if n)
    tag = f"c{VERSION}_{corner}_{temp + 100}_{k0}"
    for attempt, (opts, tmax) in enumerate(RETRY):
        net = f""".lib {CORNER_LIB} mos_{corner}
.lib {HV_LIB} mos_{corner}
.include {ROOT / 'sampler' / DESIGN}
.temp {temp}
.option temp={temp}
{opts}
Vdd vdd 0 {VDD}
Vclk  clk  0 pulse(0 {VDD} 0 1n 1n {T_TRACK - 1e-9} {T})
Vclkb clkb 0 pulse({VDD} 0 0 1n 1n {T_TRACK - 1e-9} {T})
Vin a 0 sin({VDD / 2} {0.99 * VDD / 2} {FIN} 0 0 {phase})
X1 clk clkb a b vdd 0 bootstrap
Cdac b 0 {C_DAC}
.control
set wr_singlescale
set wr_vecnames
tran 1n {SEG * T} 0 {tmax}
wrdata {tag}_data.txt {probes}
.endc
.end
"""
        try:
            _, d = run(net, tag)
        except RuntimeError:
            continue
        if "time" in d and d["time"][-1] >= SEG * T * 0.999:
            v = {k: (d[f"v({n})"] if n else np.zeros_like(d["time"])) for k, n in NODES.items()}
            tt = d["time"]
            held = np.interp(np.arange(SEG) * T + T_TRACK + 700e-9, tt, v["out"])
            early = np.interp(np.arange(SEG) * T + T_TRACK + 10e-9, tt, v["out"])
            droop = float(np.abs(held - early).max())
            stress = {}
            for name, (dn, gn, sn, bn) in DEVICES.items():
                ox = np.maximum(np.abs(v[gn] - v[sn]), np.abs(v[gn] - v[dn]))
                ds = np.abs(v[dn] - v[sn])
                stress[name] = (float(ox.max()), phase_name(tt[ox.argmax()]),
                                float(ds.max()), phase_name(tt[ds.argmax()]),
                                float(np.abs(v[gn] - v[bn]).max()))
            return corner, temp, k0, held, stress, float(v["g"].max()), attempt, droop
    return corner, temp, k0, None, None, None, len(RETRY), None


if __name__ == "__main__":
    jobs = max(1, (os.cpu_count() or 2) // 2)
    tasks = [(c, t, k0) for c in CORNERS for t in TEMPS for k0 in range(0, N, SEG)]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        segs = list(pool.map(segment, tasks))

    enob, droop, vg_max, retries, lost = {}, {}, 0.0, 0, []
    ox_worst, ds_worst = {}, {}
    for c in CORNERS:
        for t in TEMPS:
            mine = sorted([s for s in segs if s[0] == c and s[1] == t], key=lambda s: s[2])
            retries += sum(1 for s in mine if 0 < s[6] < len(RETRY))
            if any(s[3] is None for s in mine):
                lost.append(f"{c} {t} C")
                enob[(c, t)] = droop[(c, t)] = np.nan
                continue
            enob[(c, t)] = fft_metrics(np.concatenate([s[3] for s in mine]), CYCLES)["enob"]
            droop[(c, t)] = max(s[7] for s in mine) / LSB
            for s in mine:
                vg_max = max(vg_max, s[5])
                for name, (ox, oxw, ds, dsw, gb) in s[4].items():
                    where = f"{c} {t} C"
                    if name not in ox_worst or ox > ox_worst[name][0]:
                        ox_worst[name] = (ox, oxw, where)
                    if name not in ds_worst or ds > ds_worst[name][0]:
                        ds_worst[name] = (ds, dsw, where)
    print(f"design {DESIGN} ({VERSION}): {len(segs)} segments, {retries} needed a retry")
    if lost:
        print("WARNING: no setting worked for a segment in: " + ", ".join(lost))

    print("\nENOB of the held samples / worst hold droop (LSB), 479.5 kHz sine, 1.62 pF:")
    print("corner |     -40 C     |     27 C      |    125 C")
    for c in CORNERS:
        print(f"  {c}   | " + " | ".join(f"{enob[(c, t)]:5.2f} / {droop[(c, t)]:5.2f}" for t in TEMPS))
    good = {k: v for k, v in enob.items() if np.isfinite(v)}
    worst = min(good, key=good.get)
    print(f"worst ENOB: {worst[0]} at {worst[1]} C, {good[worst]:.2f} bit")

    print("\nOverstress over all corners (oxide limit from the IHP spec: lv 1.65 V, hv 3.3 V; "
          "ds guideline: lv 1.32 V, hv 3.6 V):")
    print("  dev     | oxide (gs/gd)                     | drain-source                       | g-body")
    fail_ox = fail_ds = 0
    for name in DEVICES:
        ox, oxw, oxc = ox_worst[name]
        ds, dsw, dsc = ds_worst[name]
        gb = max(s[4][name][4] for s in segs if s[4])
        f1 = "ok" if ox <= OXIDE_LIMIT[KIND[name]] else "OVER"
        f2 = "ok" if ds <= DS_LIMIT[KIND[name]] else "high"
        fail_ox += f1 != "ok"
        fail_ds += f2 != "ok"
        print(f"  {name:4s} {KIND[name]} | {ox:5.3f} V {f1:4s} {oxw:12s} {oxc:9s} | {ds:5.3f} V {f2:4s} {dsw:12s} {dsc:9s} | {gb:5.3f}")
    print(f"  highest gate voltage of the main switch: {vg_max:.3f} V")
    print(f"oxide: {'PASS' if fail_ox == 0 else f'FAIL, {fail_ox} device(s) above the limit'}; "
          f"drain-source: {fail_ds} device(s) above the guideline")

    fig, ax = plt.subplots(figsize=(8, 4))
    x = np.arange(len(CORNERS))
    for i, t in enumerate(TEMPS):
        ax.bar(x + (i - 1) * 0.27, [np.nan_to_num(enob[(c, t)]) for c in CORNERS], 0.27, label=f"{t} C")
    ax.axhline(8, color="red", ls=":", label="ADC resolution 8 bit")
    ax.set_xticks(x, CORNERS)
    ax.set(ylabel="ENOB of the held samples (bit)", ylim=(0, 14),
           title=f"Bootstrapped switch {VERSION} over corners and temperature")
    ax.legend(fontsize=8); ax.grid(alpha=0.3, axis="y")
    fig.tight_layout(); fig.savefig(OUT / f"sw_05_bootstrap_corners_{VERSION}.png", dpi=120)
    print(f"saved sw_05_bootstrap_corners_{VERSION}.png in docs/images")
