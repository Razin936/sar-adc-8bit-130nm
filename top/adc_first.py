"""Step 4.4: first conversions of the complete ADC at transistor level.

The ideal parts of top/cosim_ideal.cir are replaced by the real blocks:
  2 x sampler/bootstrap.spice  (P and N input switch, thick-oxide main switch)
  2 x dac/cdac.spice           (P and N capacitor DAC, bit switches)
  1 x comparator/strongarm.spice
and the SAR logic is still your rtl/sar_logic.v (inside top/sar_ctrl.v, run by
d_cosim). Typical corner, 27 C. For each differential input the code of the second
conversion is read (the first one starts right after reset) and compared with the
Python model of the same architecture (model/diff_sar.py).

Saves docs/images/adc_01_first_conversion.png: top plates P and N, the comparator
clock and the decisions during one conversion.

Usage (from the project root): python3 top/adc_first.py
(needs top/sar_ctrl.so: run python3 top/cosim_check.py once first)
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
from spice import run, CORNER_LIB          # noqa: E402
from diff_sar import DiffSarAdc            # noqa: E402

HV_LIB = Path(str(CORNER_LIB).replace("cornerMOSlv", "cornerMOShv"))
CAP_LIB = Path(str(CORNER_LIB).replace("cornerMOSlv", "cornerCAP"))
SO = ROOT / "top" / "sar_ctrl.so"
VDD, VCM = 1.2, 0.6
T = 1 / 12e6
INPUTS = [-1.1, -0.61, -0.013, 0.29, 0.77, 1.07]
T_READ = 2.2e-6                              # code of the second conversion is valid here
OUT = ROOT / "docs" / "images"
BITS = " ".join(f"{s}{k}" for s in "pm" for k in range(7, -1, -1))


def deck(vd, corner="tt", temp=27):
    pv = " ".join(f"p{k}" for k in range(7, -1, -1))
    mv = " ".join(f"m{k}" for k in range(7, -1, -1))
    dig_p = " ".join(f"dp{k}" for k in range(7, -1, -1))
    dig_m = " ".join(f"dm{k}" for k in range(7, -1, -1))
    code_d = " ".join(f"c{k}" for k in range(7, -1, -1))
    code_a = " ".join(f"k{k}" for k in range(7, -1, -1))
    code = "+".join(f"(v(k{k}) gt 0.6)*{1 << k}" for k in range(8))
    return f"""* complete ADC, first conversions
.lib {CORNER_LIB} mos_{corner}
.lib {HV_LIB} mos_{corner}
.lib {CAP_LIB} cap_typ
.include {ROOT / 'sampler' / 'bootstrap.spice'}
.include {ROOT / 'dac' / 'cdac.spice'}
.include {ROOT / 'comparator' / 'strongarm.spice'}
.temp {temp}
.option temp={temp} reltol=1e-4
Vdd vdd 0 {VDD}
Vref vref 0 {VDD}
Vclk clk_a 0 pulse(0 {VDD} {T / 2:.6e} 0.1n 0.1n {T / 2 - 0.1e-9:.6e} {T:.6e})
Vrst rst_a 0 pwl(0 0 100n 0 100.1n {VDD})
Vinp inp 0 {VCM + vd / 2}
Vinn inn 0 {VCM - vd / 2}

* digital part: your SAR logic (Verilator model) and the bridges to the analog nodes
Ain [clk_a rst_a outp_a outn_a] [clk rst outp outn] adcb
.model adcb adc_bridge in_low=0.5 in_high=0.7
Adut [clk rst outp outn] [sample sample_b comp_clk {dig_p} {dig_m} {code_d} done] null dut
.model dut d_cosim simulation="{SO}"
Aout [sample sample_b comp_clk {dig_p} {dig_m} {code_d} done]
+ [sample_a sampleb_a cclk_a {pv} {mv} {code_a} done_a] dacb
.model dacb dac_bridge out_low=0 out_high={VDD} t_rise=0.1n t_fall=0.1n

* analog part: your three blocks
XSP sample_a sampleb_a inp topp vdd 0 bootstrap
XSN sample_a sampleb_a inn topn vdd 0 bootstrap
XDP topp {pv} vref 0 cdac
XDN topn {mv} vref 0 cdac
XCMP cclk_a topp topn outp_a outn_a vdd 0 strongarm

.control
set wr_singlescale
set wr_vecnames
tran 0.1n 2.5u 0 1n
let code = {code}
meas tran code2 FIND code AT={T_READ:.4e}
wrdata adc_{int(round(vd * 1000)) + 2000}_data.txt v(topp) v(topn) v(cclk_a) v(outp_a) v(sample_a)
.endc
.end
"""


def sim(vd):
    meas, d = run(deck(vd), f"adc_{int(round(vd * 1000)) + 2000}")
    return vd, int(round(meas.get("code2", -1))), d


def main():
    if not SO.exists():
        sys.exit("top/sar_ctrl.so is missing: run python3 top/cosim_check.py first")
    model = DiffSarAdc()
    with ProcessPoolExecutor() as ex:
        res = list(ex.map(sim, INPUTS))
    ok = 0
    print("Complete ADC at transistor level (tt, 27 C), code of the second conversion:")
    print(" vd (V)  | transistor level | Python model")
    for vd, c, _ in res:
        cm = model.convert(VCM + vd / 2, VCM - vd / 2)
        ok += abs(c - cm) <= 1
        print(f" {vd:+6.3f}  | {c:16d} | {cm:12d}" + ("" if c == cm else f"   ({c - cm:+d})"))
    print(f"\n{ok} of {len(INPUTS)} codes within 1 LSB of the ideal model")

    # Gain: parasitic capacitance on the top plates (switch junctions, comparator
    # input, wiring) attenuates the DAC steps but not the sampled input (4.1,
    # point 3), so the codes spread out. Fit the gain and the parasitic it implies,
    # then compare again with the model that includes this parasitic.
    vds = np.array([r[0] for r in res])
    cs = np.array([r[1] for r in res], float)
    x = vds / (2 * VDD / 256)
    gain = np.sum(x * (cs - 127.5)) / np.sum(x * x)
    c_tot = 256 * 6.32e-15
    c_par = c_tot * (gain - 1)
    model_p = DiffSarAdc(c_par=max(c_par, 0.0))
    ok_p = 0
    print(f"\nGain {gain:.4f} -> top-plate parasitic about {c_par * 1e15:.1f} fF per side")
    print(" vd (V)  | transistor level | model with this parasitic")
    for vd, c, _ in res:
        cm = model_p.convert(VCM + vd / 2, VCM - vd / 2)
        ok_p += abs(c - cm) <= 1
        print(f" {vd:+6.3f}  | {c:16d} | {cm:12d}" + ("" if c == cm else f"   ({c - cm:+d})"))
    print(f"\n{ok_p} of {len(INPUTS)} codes within 1 LSB of the model with parasitic")

    vd, c, d = res[3]
    t = d["time"] * 1e6
    m = (t > 1.0) & (t < 2.25)
    fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True,
                           gridspec_kw={"height_ratios": [3, 1]})
    ax[0].plot(t[m], d["v(topp)"][m], label="top plate P")
    ax[0].plot(t[m], d["v(topn)"][m], label="top plate N")
    ax[0].plot(t[m], d["v(sample_a)"][m] * 0.1 + 1.1, color="gray", lw=0.8, label="sample (tracking when high)")
    ax[0].set(ylabel="V", title=f"Transistor-level conversion, vd = {vd} V -> code {c}")
    ax[0].legend(fontsize=8)
    ax[1].plot(t[m], d["v(cclk_a)"][m], lw=0.6, color="gray", label="comparator clock")
    ax[1].plot(t[m], d["v(outp_a)"][m], lw=0.8, label="comparator outp")
    ax[1].set(xlabel="Time (us)", ylabel="V")
    ax[1].legend(fontsize=8, loc="upper right")
    for a in ax:
        a.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "adc_01_first_conversion.png", dpi=120)
    print("saved adc_01_first_conversion.png in docs/images")


if __name__ == "__main__":
    main()
