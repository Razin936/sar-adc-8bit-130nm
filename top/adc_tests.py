"""Step 4.5: sine (ENOB) and ramp (DNL / INL) tests of the complete transistor-level
ADC: 2 x bootstrap switch, 2 x capacitor DAC, StrongARM comparator, and your
rtl/sar_logic.v running inside ngspice (top/sar_ctrl.so, d_cosim).

Long runs are split into segments that run in parallel (8 cores): each segment
starts with a reset and one warm-up conversion that is thrown away, then converts
SEG samples. The input continues exactly where the previous segment ended, so the
segments join into one record:
  sine: 1024 samples, 491 cycles (479.5 kHz, near Nyquist), -1 dBFS (89 % of full
        scale; the 61 fF top-plate parasitic found in 4.4 shrinks the range by 3.8 %,
        so a larger sine would touch codes 0 and 255)
  ramp: 8 conversions per code, from beyond negative to beyond positive full
        scale, histogram method (model/metrics.py)
If ngspice stops a segment with "timestep too small" (clock edges at the switch
gates, as in 3.2d), the segment is repeated with other solver settings; the
retries are counted and printed. A conversion takes exactly 12 clocks = 1 us; the switches open (hold) at
375 ns + n x 1 us after reset, the code of that conversion is read 1.25 us later.

Codes are saved in top/results/ (used again in 4.6 for the code-by-code
comparison with the models). Saves docs/images/adc_02_sine.png and
adc_03_dnl_inl.png.

Usage (from the project root):
  python3 top/adc_tests.py             sine and ramp (about 20 min on 8 cores)
  python3 top/adc_tests.py sine        or: ramp
"""
import contextlib
import os
import sys
import time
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
from metrics import fft_metrics, dnl_inl   # noqa: E402
from diff_sar import DiffSarAdc            # noqa: E402
C_PAR = 10.6e-15                           # top-plate parasitic per side, fitted in 4.4 with comparator v3 (v2: 61 fF)

HV_LIB = Path(str(CORNER_LIB).replace("cornerMOSlv", "cornerMOShv"))
CAP_LIB = Path(str(CORNER_LIB).replace("cornerMOSlv", "cornerCAP"))
SO = ROOT / "top" / "sar_ctrl.so"
RES = ROOT / "top" / "results"
OUT = ROOT / "docs" / "images"
VDD, VCM = 1.2, 0.6
T = 1e-6                                   # one conversion
TCLK = T / 12
T_HOLD0 = 375e-9                           # first hold after reset
T_READ = 1.25e-6                           # code valid this long after its hold
SEG = 64
N_SINE, CYC, AMP = 1024, 491, 0.89       # -1 dBFS, the usual test level
FIN = CYC / N_SINE / T
HITS = 8
V_RAMP = 1.20                              # ramp from -V_RAMP to +V_RAMP (beyond full scale)
# settings tried in turn when ngspice stops with "timestep too small" (as in 3.2d):
# (extra options, maximum time step)
RETRY = [("", "1n"), (".option reltol=1e-4 itl4=100", "1n"), (".option klu itl4=100", "1n"),
         (".option itl4=100 cshunt=1e-17", "1n"), (".option itl4=100", "0.2n")]


def header(corner, temp, opts):
    pv = " ".join(f"p{k}" for k in range(7, -1, -1))
    mv = " ".join(f"m{k}" for k in range(7, -1, -1))
    dp = " ".join(f"dp{k}" for k in range(7, -1, -1))
    dm = " ".join(f"dm{k}" for k in range(7, -1, -1))
    cd = " ".join(f"c{k}" for k in range(7, -1, -1))
    ca = " ".join(f"k{k}" for k in range(7, -1, -1))
    return f"""* complete ADC
.lib {CORNER_LIB} mos_{corner}
.lib {HV_LIB} mos_{corner}
.lib {CAP_LIB} cap_typ
.include {ROOT / 'sampler' / 'bootstrap.spice'}
.include {ROOT / 'dac' / 'cdac.spice'}
.include {ROOT / 'comparator' / 'strongarm.spice'}
.temp {temp}
.option temp={temp}
{opts}
Vdd vdd 0 {VDD}
Vref vref 0 {VDD}
Vclk clk_a 0 pulse(0 {VDD} {TCLK / 2:.6e} 0.1n 0.1n {TCLK / 2 - 0.1e-9:.6e} {TCLK:.6e})
Vrst rst_a 0 pwl(0 0 100n 0 100.1n {VDD})
Ain [clk_a rst_a outp_a outn_a] [clk rst outp outn] adcb
.model adcb adc_bridge in_low=0.5 in_high=0.7
Adut [clk rst outp outn] [sample sample_b comp_clk {dp} {dm} {cd} done] null dut
.model dut d_cosim simulation="{SO}"
Aout [sample sample_b comp_clk {dp} {dm} {cd} done]
+ [sample_a sampleb_a cclk_a {pv} {mv} {ca} done_a] dacb
.model dacb dac_bridge out_low=0 out_high={VDD} t_rise=0.1n t_fall=0.1n
XSP sample_a sampleb_a inp topp vdd 0 bootstrap
XSN sample_a sampleb_a inn topn vdd 0 bootstrap
XDP topp {pv} vref 0 cdac
XDN topn {mv} vref 0 cdac
XCMP cclk_a topp topn outp_a outn_a vdd 0 strongarm
"""


def segment(args):
    """Convert samples k0 .. k0+n-1 of a test; returns the codes (None if all retries fail)."""
    kind, k0, n, corner, temp = args
    t1 = T_HOLD0 + T                       # hold of the first kept conversion
    tstop = t1 + (n - 1) * T + T_READ + 0.05e-6
    if kind == "sine":
        # vd(t) = A sin(2 pi FIN t + psi), with the sample at t1 being global sample k0
        psi = (360.0 * FIN * (k0 * T - t1)) % 360.0
        a = AMP * VDD                      # amplitude of vd (full scale is +-VDD)
        src = (f"Vinp inp 0 sin({VCM} {a / 2:.6e} {FIN:.6e} 0 0 {psi:.6f})\n"
               f"Vinn inn 0 sin({VCM} {-a / 2:.6e} {FIN:.6e} 0 0 {psi:.6f})\n")
    else:
        step = 2 * VDD / 256 / HITS
        v0 = -V_RAMP + (k0 - 1) * step     # value at t1 - T, linear in time
        v1 = v0 + (tstop - (t1 - T)) / T * step
        src = (f"Vinp inp 0 pwl(0 {VCM + v0 / 2:.6e} {t1 - T:.6e} {VCM + v0 / 2:.6e} {tstop:.6e} {VCM + v1 / 2:.6e})\n"
               f"Vinn inn 0 pwl(0 {VCM - v0 / 2:.6e} {t1 - T:.6e} {VCM - v0 / 2:.6e} {tstop:.6e} {VCM - v1 / 2:.6e})\n")
    bits = " ".join(f"v(k{k})" for k in range(7, -1, -1))
    tag = f"t_{kind}_{corner}_{temp + 100}_{k0}"
    for attempt, (opts, tmax) in enumerate(RETRY):
        net = header(corner, temp, opts) + src + f""".control
set wr_singlescale
set wr_vecnames
tran 0.1n {tstop:.6e} 0 {tmax}
wrdata {tag}_data.txt {bits}
.endc
.end
"""
        try:
            with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet):
                _, d = run(net, tag)        # a failed try only prints its log: keep it quiet
        except RuntimeError:
            continue
        if not d or d["time"][-1] < tstop * 0.999:
            continue
        tr = t1 + np.arange(n) * T + T_READ
        code = np.zeros(n, int)
        for k in range(8):
            code += (np.interp(tr, d["time"], d[f"v(k{k})"]) > 0.6).astype(int) << k
        return kind, k0, code, attempt
    return kind, k0, None, len(RETRY)


def collect(kind, n_total, corner, temp, ex):
    jobs = [(kind, k0, min(SEG, n_total - k0), corner, temp) for k0 in range(0, n_total, SEG)]
    res = sorted(ex.map(segment, jobs), key=lambda r: r[1])
    lost = [r[1] for r in res if r[2] is None]
    retries = sum(1 for r in res if 0 < r[3] < len(RETRY))
    if lost:
        sys.exit(f"{kind}: segments starting at {lost} failed with every setting "
                 f"(logs in comparator/sim/t_{kind}_*.log)")
    return np.concatenate([r[2] for r in res]), len(jobs), retries


def main():
    what = sys.argv[1:] or ["sine", "ramp"]
    corner, temp = "tt", 27
    if not SO.exists():
        sys.exit("top/sar_ctrl.so is missing: run python3 top/cosim_check.py first")
    RES.mkdir(exist_ok=True)
    with ProcessPoolExecutor() as ex:
        if "sine" in what:
            t0 = time.time()
            codes, nseg, retr = collect("sine", N_SINE, corner, temp, ex)
            f = fft_metrics(codes, CYC)
            np.savez(RES / f"sine_{corner}_{temp}.npz", codes=codes, fin=FIN, amp=AMP)
            print(f"Sine, {N_SINE} samples, {FIN / 1e3:.1f} kHz, {AMP:.0%} of full scale "
                  f"({nseg} segments, {retr} retries, {time.time() - t0:.0f} s):")
            model = DiffSarAdc(c_par=C_PAR)
            vd = AMP * VDD * np.sin(2 * np.pi * FIN * np.arange(N_SINE) * T)
            ref = np.array([model.convert(VCM + v / 2, VCM - v / 2) for v in vd])
            fm = fft_metrics(ref, CYC)
            print(f"  transistor level: SNDR {f['sndr']:.2f} dB, SFDR {f['sfdr']:.2f} dB, ENOB {f['enob']:.2f} bit, "
                  f"codes {codes.min()} to {codes.max()}")
            print(f"  Python model, same input and {C_PAR * 1e15:.1f} fF parasitic: SNDR {fm['sndr']:.2f} dB, ENOB {fm['enob']:.2f} bit "
                  f"(quantization only)")
            fig, ax = plt.subplots(1, 2, figsize=(13, 4))
            ax[0].plot(codes[:120], ".-", lw=0.6, ms=3)
            ax[0].set(xlabel="Sample", ylabel="Code", title="First 120 output codes (479.5 kHz sine)")
            spec = f["spectrum_dbc"]
            ax[1].plot(np.arange(len(spec)) / N_SINE, spec, lw=0.8)
            ax[1].set(xlabel="Frequency (fraction of the 1 MS/s sample rate)", ylabel="dBc", ylim=(-110, 5),
                      title=f"Transistor level: SNDR {f['sndr']:.1f} dB, ENOB {f['enob']:.2f} bit (model {fm['enob']:.2f} bit)")
            for a in ax:
                a.grid(alpha=0.3)
            fig.tight_layout(); fig.savefig(OUT / "adc_02_sine.png", dpi=120)
            print("  saved adc_02_sine.png")
        if "ramp" in what:
            t0 = time.time()
            n_ramp = int(round(2 * V_RAMP / (2 * VDD / 256 / HITS))) + 1
            codes, nseg, retr = collect("ramp", n_ramp, corner, temp, ex)
            np.savez(RES / f"ramp_{corner}_{temp}.npz", codes=codes, v_ramp=V_RAMP, hits=HITS)
            r = dnl_inl(codes, 8)
            mono = int(np.sum(np.diff(codes) < 0))
            print(f"Ramp, {n_ramp} conversions, {HITS} per code ({nseg} segments, {retr} retries, "
                  f"{time.time() - t0:.0f} s):")
            print(f"  max |DNL| {np.abs(r['dnl']).max():.3f} LSB, max |INL| {np.abs(r['inl']).max():.3f} LSB, "
                  f"missing codes {r['missing_codes']}, steps down (non-monotonic) {mono}")
            fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
            ax[0].plot(r["codes"], r["dnl"], lw=0.8)
            ax[0].set(ylabel="DNL (LSB)", title=f"Transistor-level ADC, ramp with {HITS} conversions per code")
            ax[1].plot(r["codes"], r["inl"], lw=0.8, color="tab:orange")
            ax[1].set(xlabel="Code", ylabel="INL (LSB)")
            for a in ax:
                a.grid(alpha=0.3)
            fig.tight_layout(); fig.savefig(OUT / "adc_03_dnl_inl.png", dpi=120)
            print("  saved adc_03_dnl_inl.png")


if __name__ == "__main__":
    main()
