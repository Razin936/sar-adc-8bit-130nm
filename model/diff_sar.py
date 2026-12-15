"""Part 4.1: behavioural model of the fully differential SAR ADC that will be built
at transistor level (the golden reference for Step 4).

Architecture (decided in 4.1):
  two bootstrapped switches sample vinp and vinn on the top plates P and N of two
  identical capacitor DACs (dac/cdac.spice); the StrongARM comparator compares P
  with N. The DACs use the same 8-bit word D:
    P side: bottom plate of group k at vref when bit k = 0 (inverted bits)
    N side: bottom plate of group k at vref when bit k = 1
  During sampling the word is held at S = 128 (0x80). Charge conservation then gives
    Vp = vinp - vref * (D - S) / 256 * a,   Vn = vinn + vref * (D - S) / 256 * a
  with a = Ctot / (Ctot + Cpar) (top-plate parasitic attenuation, a = 1 ideally).
  P and N move by the same amount in opposite directions, so the common mode stays
  at the input common mode, and both only move toward each other.
  The trial bit is kept when Vp >= Vn, i.e. vd = vinp - vinn >= 2 vref (D - S)/256 a.

With a = 1 this is exactly the single-ended model (model/sar_adc.py) for the input
  vin_se = (vd + vref) / 2,
so the Python and SystemVerilog models stay the reference for the transistor level.

Checks (python3 model/diff_sar.py):
  1. ideal differential model versus single-ended model, ramp and sine: codes equal
  2. top-plate voltages during conversions: inside 0 to 1.2 V, common mode constant
  3. top-plate parasitic capacitance: gain error, and how much input range is left
Saves docs/images/model_10_differential.png.
"""
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from sar_adc import SarAdc
from metrics import fft_metrics

OUT = Path(__file__).resolve().parent.parent / "docs" / "images"


class DiffSarAdc:
    def __init__(self, n_bits=8, vref=1.2, caps_p=None, caps_n=None, c_par=0.0,
                 c_unit=6.32e-15, comp_offset=0.0, comp_noise=0.0, seed=None):
        self.n_bits, self.vref = n_bits, vref
        w = [2 ** (n_bits - 1 - i) for i in range(n_bits)] + [1]      # MSB .. LSB, dummy
        self.cp = np.asarray(caps_p if caps_p is not None else w, float) * c_unit
        self.cn = np.asarray(caps_n if caps_n is not None else w, float) * c_unit
        self.c_par = c_par                    # F, extra capacitance on each top plate
        self.comp_offset, self.comp_noise = comp_offset, comp_noise
        self.sample_word = 1 << (n_bits - 1)  # S = 0x80 while sampling
        self.rng = np.random.default_rng(seed)

    def _bits(self, word):
        return np.array([(word >> (self.n_bits - 1 - i)) & 1 for i in range(self.n_bits)])

    def _bottoms(self, word):
        """Bottom-plate voltages of P and N groups (dummy always at 0)."""
        b = self._bits(word)
        vp = np.append((1 - b) * self.vref, 0.0)
        vn = np.append(b * self.vref, 0.0)
        return vp, vn

    def tops(self, vinp, vinn, word):
        """Top-plate voltages for a given word, after sampling at sample_word."""
        sp, sn = self._bottoms(self.sample_word)
        bp, bn = self._bottoms(word)
        vp = vinp + np.dot(self.cp, bp - sp) / (self.cp.sum() + self.c_par)
        vn = vinn + np.dot(self.cn, bn - sn) / (self.cn.sum() + self.c_par)
        return vp, vn

    def convert(self, vinp, vinn, trace=False):
        word, steps = 0, []
        for i in range(self.n_bits):
            trial = word | (1 << (self.n_bits - 1 - i))
            vp, vn = self.tops(vinp, vinn, trial)
            steps.append((vp, vn))
            noise = self.comp_noise * self.rng.standard_normal()
            word = trial if vp - vn + self.comp_offset + noise >= 0 else word
        return (word, steps) if trace else word


def main():
    vref, vcm = 1.2, 0.6
    se = SarAdc()

    # 1. ideal: same codes as the single-ended model (ramp with 16 points per code, sine).
    # Points are placed between code thresholds: a point exactly on a threshold can
    # round either way in floating point and is not a real difference.
    step = 2 * vref / 256 / 16
    vd = -vref - 0.02 + (np.arange(int(2.04 * vref / step)) + 0.5) * step
    d = DiffSarAdc()
    c_diff = np.array([d.convert(vcm + v / 2, vcm - v / 2) for v in vd])
    c_se = se.convert_array((vd + vref) / 2)
    mism = int(np.sum(c_diff != c_se))
    n, cyc = 1024, 491
    sine = 0.99 * vref * np.sin(2 * np.pi * cyc * np.arange(n) / n)
    codes = np.array([d.convert(vcm + v / 2, vcm - v / 2) for v in sine])
    f = fft_metrics(codes, cyc)
    print(f"1. ideal differential model versus single-ended model: {mism} of {vd.size} ramp codes differ")
    print(f"   sine 479.5 kHz near full scale: SNDR {f['sndr']:.2f} dB, ENOB {f['enob']:.2f} bit")

    # 2. top-plate voltages over many conversions
    lo, hi, cm_dev = 9.0, -9.0, 0.0
    for v in np.linspace(-vref, vref, 97):
        _, steps = d.convert(vcm + v / 2, vcm - v / 2, trace=True)
        for vp, vn in steps:
            lo, hi = min(lo, vp, vn), max(hi, vp, vn)
            cm_dev = max(cm_dev, abs((vp + vn) / 2 - vcm))
    print(f"2. top plates during conversion: {lo:.3f} V to {hi:.3f} V, "
          f"common mode within {cm_dev * 1e3:.3f} mV of {vcm} V")

    # 3. top-plate parasitic: gain error and code range for a full-scale input
    print("3. top-plate parasitic capacitance (per side) -> gain error:")
    pars = [0, 10e-15, 20e-15, 40e-15, 80e-15]
    gains = []
    for cpar in pars:
        dp = DiffSarAdc(c_par=cpar)
        lo_c = dp.convert(vcm - vref / 2, vcm + vref / 2)
        hi_c = dp.convert(vcm + vref / 2, vcm - vref / 2)
        a = dp.cp.sum() / (dp.cp.sum() + cpar)
        gains.append(100 * (1 / a - 1))
        print(f"   {cpar * 1e15:4.0f} fF: input range shrinks by {gains[-1]:.2f} %, "
              f"full-scale input gives codes {lo_c} and {hi_c}; "
              f"sine amplitude below {100 * a:.1f} % avoids clipping")

    fig, ax = plt.subplots(1, 3, figsize=(16, 4))
    for v, st in ((0.9, "-"), (-0.35, "--")):
        word, steps = d.convert(vcm + v / 2, vcm - v / 2, trace=True)
        s = np.array(steps)
        k = np.arange(1, 9)
        ax[0].step(k, s[:, 0], st, where="mid", label=f"top P, vd = {v} V")
        ax[0].step(k, s[:, 1], st, where="mid", label=f"top N, vd = {v} V")
        ax[0].step(k, s.mean(axis=1), ":", where="mid", color="gray")
    ax[0].set(xlabel="Bit decision (1 = MSB)", ylabel="Top plate (V)", ylim=(0, 1.2),
              title="Top plates move toward each other, common mode 0.6 V")
    ax[0].legend(fontsize=7)
    ax[1].plot(vd, c_diff, lw=0.8, label="differential model")
    ax[1].plot(vd, c_se, "--", lw=0.8, label="single-ended model, (vd + 1.2) / 2")
    ax[1].set(xlabel="Differential input vd (V)", ylabel="Code",
              title=f"Same codes: {mism} differences")
    ax[1].legend(fontsize=8)
    ax[2].plot(np.array(pars) * 1e15, gains, "o-")
    ax[2].set(xlabel="Top-plate parasitic per side (fF)", ylabel="Input range lost (%)",
              title="Parasitic capacitance only scales the range")
    for x in ax:
        x.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "model_10_differential.png", dpi=120)
    print("saved model_10_differential.png in docs/images")


if __name__ == "__main__":
    main()
