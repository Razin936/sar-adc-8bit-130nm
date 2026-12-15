"""Step 4.8: power of the complete ADC and its figure of merit.

One run of 64 conversions of the 479.5 kHz sine (tt, 27 C, -1 dBFS). Each block
gets its own 1.2 V source, so the energy can be split:
  comparator      StrongARM: charges its internal nodes once per clock (12 per sample)
  switches        the two bootstrapped sampling switches
  DAC reference   vref: charge pulled from the reference by the bit switches into
                  the capacitor arrays
The SAR logic is not included: in this simulation it is the Verilog model (no
transistors); its share is estimated from the synthesized gate count (Step 2:
187 generic cells) and listed separately as an estimate.
Average power over the 64 conversions after the warm-up, then the Walden figure
of merit FoM = P / (2^ENOB x fs) with ENOB from 4.5.

Usage (from the project root): python3 top/adc_power.py
"""
import contextlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "top"))
import adc_tests as A                      # noqa: E402

ENOB = 7.86                                # 4.5, tt 27 C
FS = 1e6
N = 64
# digital estimate: 187 cells, about 1/4 switching per clock, about 2 fF effective
# per cell at 1.2 V and 12 MHz -> 187 * 0.25 * 2e-15 * 1.2**2 * 12e6 (rough)
P_LOGIC_EST = 187 * 0.25 * 2e-15 * 1.2 ** 2 * 12e6


def main():
    t1 = A.T_HOLD0 + A.T
    tstop = t1 + (N - 1) * A.T + A.T_READ + 0.05e-6
    t_a, t_b = t1 - A.T_HOLD0, t1 - A.T_HOLD0 + N * A.T     # 64 whole conversion periods
    a = A.AMP * A.VDD
    src = (f"Vinp inp 0 sin({A.VCM} {a / 2:.6e} {A.FIN:.6e} 0 0 0)\n"
           f"Vinn inn 0 sin({A.VCM} {-a / 2:.6e} {A.FIN:.6e} 0 0 0)\n"
           f"Vdc vdd_c 0 {A.VDD}\nVds vdd_s 0 {A.VDD}\n")
    for opts, tmax in A.RETRY:
        h = A.header("tt", 27, opts)
        h = h.replace("XCMP cclk_a topp topn outp_a outn_a vdd 0 strongarm",
                      "XCMP cclk_a topp topn outp_a outn_a vdd_c 0 strongarm")
        h = h.replace("XSP sample_a sampleb_a inp topp vdd 0 bootstrap",
                      "XSP sample_a sampleb_a inp topp vdd_s 0 bootstrap")
        h = h.replace("XSN sample_a sampleb_a inn topn vdd 0 bootstrap",
                      "XSN sample_a sampleb_a inn topn vdd_s 0 bootstrap")
        net = h + src + f""".control
tran 0.1n {tstop:.6e} 0 {tmax}
meas tran icmp AVG i(vdc) FROM={t_a:.6e} TO={t_b:.6e}
meas tran isw AVG i(vds) FROM={t_a:.6e} TO={t_b:.6e}
meas tran iref AVG i(vref) FROM={t_a:.6e} TO={t_b:.6e}
.endc
.end
"""
        try:
            with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet):
                m, _ = A.run(net, "power_tt_127")
        except RuntimeError:
            continue
        if all(k in m for k in ("icmp", "isw", "iref")):
            break
    else:
        sys.exit("power run failed with every setting")

    parts = {"comparator": -m["icmp"] * A.VDD, "sampling switches": -m["isw"] * A.VDD,
             "DAC reference": -m["iref"] * A.VDD}
    p_an = sum(parts.values())
    p_tot = p_an + P_LOGIC_EST
    print(f"Average power over {N} conversions (tt, 27 C, 1 MS/s, 479.5 kHz sine at -1 dBFS):")
    for k, p in parts.items():
        print(f"  {k:18s} {p * 1e6:7.2f} uW  ({p / FS * 1e12:6.2f} pJ per conversion)")
    print(f"  {'analog total':18s} {p_an * 1e6:7.2f} uW")
    print(f"  {'SAR logic (est.)':18s} {P_LOGIC_EST * 1e6:7.2f} uW  (rough estimate, no transistors simulated)")
    print(f"  {'total':18s} {p_tot * 1e6:7.2f} uW")
    fom = p_tot / (2 ** ENOB * FS)
    print(f"\nWalden FoM = P / (2^ENOB x fs) = {fom * 1e15:.1f} fJ per conversion step (ENOB {ENOB} bit)")


if __name__ == "__main__":
    main()
