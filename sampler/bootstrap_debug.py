"""Debug helper for 3.2d, round 3: solver options on the cases that fail.

Round 1: only default settings finish, and only at tt 27 C.
Round 2: non-overlapping clocks do not fix it either.
All failures: "timestep too small" at node x1.g, right at a clock edge, where
Newton's method does not converge at that time point. ngspice gives up after
itl4 = 10 iterations per time point by default. This round tries the usual
convergence aids, each on two cases that failed before (tt -40 C at 194 us,
ss -40 C at 121 us), simulating 0 to 300 us so it is quick.
Usage (from the project root): python3 sampler/bootstrap_debug.py 2>&1 | grep -E " C, "
"""
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "comparator"))
sys.path.insert(0, str(ROOT / "model"))
from spice import run, CORNER_LIB          # noqa: E402
from metrics import fft_metrics            # noqa: E402

VDD, C_DAC, N, CYCLES, T, T_TRACK, EDGE = 1.2, 1.62e-12, 1024, 491, 1e-6, 250e-9, 1e-9
FIN = CYCLES / N / T
GAP = 1e-9

T_SIM = 300e-6
OPTIONS = {
    "R0 default":                 "",
    "R1 itl4=100":                ".option itl4=100",
    "R2 itl4=100 + cshunt 10 aF": ".option itl4=100 cshunt=1e-17",
    "R3 KLU solver + itl4=100":   ".option klu itl4=100",
    "R4 itl4=100, max step 0.5n": ".option itl4=100",
    "R5 itl4=100 + reltol 1e-4":  ".option itl4=100 reltol=1e-4",
}
TRIALS = [(c, t, 0, k) for k in OPTIONS for c, t in (("tt", -40), ("ss", -40))]


def clocks(gap):
    """clk high for T_TRACK starting at gap; clkb low from 0 to T_TRACK + 2 gap."""
    return (f"Vclk  clk  0 pulse(0 {VDD} {gap} {EDGE} {EDGE} {T_TRACK - EDGE} {T})\n"
            f"Vclkb clkb 0 pulse({VDD} 0 0 {EDGE} {EDGE} {T_TRACK + 2 * gap - EDGE} {T})\n")


def trial(args):
    corner, temp, gap, key = args
    tag = f"{corner}_{temp + 100}_{key.split()[0]}"
    tmax = "0.5n" if key.startswith("R4") else "5n"
    net = f""".lib {CORNER_LIB} mos_{corner}
.include {ROOT / 'sampler' / 'bootstrap.spice'}
.temp {temp}
.option temp={temp}
{OPTIONS[key]}
Vdd vdd 0 {VDD}
{clocks(gap)}
Vin a 0 sin({VDD / 2} {0.99 * VDD / 2} {FIN})
X1 clk clkb a b vdd 0 bootstrap
Cdac b 0 {C_DAC}
.control
set wr_singlescale
set wr_vecnames
tran 1n {T_SIM} 0 {tmax}
wrdata dbg_{tag}_data.txt v(b)
.endc
.end
"""
    try:
        _, d = run(net, f"dbg_{tag}")
    except RuntimeError:
        d = {}
    log = (ROOT / "comparator" / "sim" / f"dbg_{tag}.log").read_text()
    m = re.search(r"Timestep too small; time = ([-+0-9.eE]+)", log)
    label = f"{key:28s} {corner} {temp:4d} C, "
    if m or "time" not in d:
        return label, f"FAILED at {float(m.group(1)) * 1e6:7.1f} us" if m else "FAILED"
    return label, f"finished {T_SIM * 1e6:.0f} us"


if __name__ == "__main__":
    jobs = max(1, (os.cpu_count() or 2) // 2)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for label, result in pool.map(trial, TRIALS):
            print(f"{label:42s} {result}", flush=True)
