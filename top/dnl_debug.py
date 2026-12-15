"""Step 4.5 debug: where does the DNL at codes 127, 63 / 191, 31 / 95 / 223 come from?

The full ramp (no mismatch at all) showed wide codes just below the major
transitions: 127 (+0.69 LSB), 63 and 191 (+0.30), 31, 95, 223 (+0.17). The
pattern halves with the bit weight, so every decision taken after a large DAC
step is shifted a little: a systematic effect, not noise.

Suspects, each removed in turn by replacing one block with an ideal one:
  real       all transistor-level blocks (the original result)
  ideal_cmp  ideal comparator (no input capacitance, no kickback), real switches
  ideal_sw   ideal sampling switches (no junction capacitance), real comparator
The DACs are always real. For each variant three short ramps are run, each
covering 9 codes around 127, 63 and 191 with 8 conversions per code, and the
width of every code is printed (8 = ideal for this ramp, after the 3.8 % gain).

Result of the first run: with an ideal comparator the wide codes are gone, with
ideal switches they stay, so the comparator causes it: its large input pair
(8u / 0.5u, sized for offset in 3.1) kicks charge onto the floating top plates and
loads them with a voltage-dependent gate capacitance.

Second run (python3 top/dnl_debug.py pair): the same ramps with smaller input
pairs. In the differential converter the comparator offset only shifts all codes
together (no DNL), and the LSB is 9.4 mV instead of 4.7 mV, so a smaller pair is
affordable; offset and noise are re-checked afterwards.

Usage (from the project root):
  python3 top/dnl_debug.py          ideal comparator / ideal switches (about 3 min)
  python3 top/dnl_debug.py pair     input pair sizes (about 5 min)
"""
import contextlib
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "top"))
import adc_tests as A                      # noqa: E402

IDEAL_CMP = """Bcp outp_a 0 V=(V(cclk_a)>0.6 && V(topp)>V(topn)) ? 1.2 : 0
Bcn outn_a 0 V=(V(cclk_a)>0.6 && V(topp)<=V(topn)) ? 1.2 : 0
"""
IDEAL_SW = """S1 inp topp sample_a 0 swi
S2 inn topn sample_a 0 swi
.model swi sw vt=0.6 vh=0.05 ron=500 roff=1e15
"""
CENTERS = [63, 127, 191]
HALF = 4                                   # codes on each side of the centre
GAIN = 1.038                               # from 4.4


PAIRS = {"pair_8u_0.5u": ("8u", "0.5u"), "pair_4u_0.26u": ("4u", "0.26u"),
         "pair_2u_0.26u": ("2u", "0.26u"), "pair_2u_0.13u": ("2u", "0.13u")}


def comparator_file(variant):
    """strongarm.spice with another input pair size, written to comparator/sim."""
    w, l = PAIRS[variant]
    text = (ROOT / "comparator" / "strongarm.spice").read_text()
    text = text.replace("w=8u l=0.5u ", f"w={w} l={l} ")
    f = ROOT / "comparator" / "sim" / f"strongarm_{variant}.spice"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)
    return f


def header(variant, opts):
    h = A.header("tt", 27, opts)
    if variant in PAIRS:
        h = h.replace(f".include {ROOT / 'comparator' / 'strongarm.spice'}",
                      f".include {comparator_file(variant)}")
    if variant == "ideal_cmp":
        h = h.replace("XCMP cclk_a topp topn outp_a outn_a vdd 0 strongarm\n", IDEAL_CMP)
    if variant == "ideal_sw":
        h = h.replace("XSP sample_a sampleb_a inp topp vdd 0 bootstrap\n"
                      "XSN sample_a sampleb_a inn topn vdd 0 bootstrap\n", IDEAL_SW)
    return h


def job(args):
    variant, center = args
    lsb = 2 * A.VDD / 256
    step = lsb / A.HITS
    v_lo = (center - HALF - 128) * lsb / GAIN - lsb       # a bit below the first code
    k0 = int((v_lo + A.V_RAMP) / step)
    n = (2 * HALF + 3) * A.HITS
    t1 = A.T_HOLD0 + A.T
    tstop = t1 + (n - 1) * A.T + A.T_READ + 0.05e-6
    v0 = -A.V_RAMP + (k0 - 1) * step
    v1 = v0 + (tstop - (t1 - A.T)) / A.T * step
    src = (f"Vinp inp 0 pwl(0 {A.VCM + v0 / 2:.6e} {t1 - A.T:.6e} {A.VCM + v0 / 2:.6e} {tstop:.6e} {A.VCM + v1 / 2:.6e})\n"
           f"Vinn inn 0 pwl(0 {A.VCM - v0 / 2:.6e} {t1 - A.T:.6e} {A.VCM - v0 / 2:.6e} {tstop:.6e} {A.VCM - v1 / 2:.6e})\n")
    bits = " ".join(f"v(k{k})" for k in range(7, -1, -1))
    tag = f"dbg_{variant}_{center}"
    for opts, tmax in A.RETRY:
        net = header(variant, opts) + src + f""".control
set wr_singlescale
set wr_vecnames
tran 0.1n {tstop:.6e} 0 {tmax}
wrdata {tag}_data.txt {bits}
.endc
.end
"""
        try:
            with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet):
                _, d = A.run(net, tag)
        except RuntimeError:
            continue
        if not d or d["time"][-1] < tstop * 0.999:
            continue
        tr = t1 + np.arange(n) * A.T + A.T_READ
        code = np.zeros(n, int)
        for k in range(8):
            code += (np.interp(tr, d["time"], d[f"v(k{k})"]) > 0.6).astype(int) << k
        return variant, center, code
    return variant, center, None


def main():
    variants = list(PAIRS) if sys.argv[1:] == ["pair"] else ["real", "ideal_cmp", "ideal_sw"]
    jobs = [(v, c) for v in variants for c in CENTERS]
    with ProcessPoolExecutor() as ex:
        res = {(v, c): code for v, c, code in ex.map(job, jobs)}
    print(f"Hits per code ({A.HITS} conversions per LSB of input; about {A.HITS / GAIN:.1f} is normal "
          f"because of the 3.8 % gain):\n")
    for c in CENTERS:
        codes = list(range(c - HALF + 1, c + HALF + 1))
        print(f"around code {c}:  " + " ".join(f"{k:4d}" for k in codes))
        for v in variants:
            code = res[(v, c)]
            if code is None:
                print(f"  {v:14s}  failed")
                continue
            h = np.bincount(code, minlength=256)
            print(f"  {v:14s}  " + " ".join(f"{h[k]:4d}" for k in codes))
        print()


if __name__ == "__main__":
    main()
