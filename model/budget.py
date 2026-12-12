"""Part 1.5: error budget and block specs from the system model.

Process data (IHP SG13G2 open process spec rev. 1.2, section 2.12, MIM capacitor):
  area capacitance 1.5 fF/um2 (1.35 to 1.65), perimeter capacitance 0.04 fF/um.
The spec gives no matching coefficient, so A_C is an ASSUMPTION (typical MIM values
are 0.5 to 1 %um); the unit cap is sized with a factor 3 margin to cover it.
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sar_adc import SarAdc, mismatched_caps
from metrics import sine_input, fft_metrics, ramp_codes, dnl_inl

# ---- inputs ---------------------------------------------------------------
N_BITS, VREF, FS = 8, 1.2, 1e6           # resolution, reference (V), sample rate (S/s)
ENOB_TARGET = 7.5
C_AREA, C_PERIM = 1.5, 0.04             # fF/um2, fF/um (IHP spec)
A_C = 1.0                               # %um, assumed MIM matching coefficient
SIGMA_U_LIMIT = 1.5                     # %, from error_sweep.py (DNL 95 % < 0.5 LSB)
KT = 1.380649e-23 * 300
LSB = VREF / 2 ** N_BITS

# ---- 1. ENOB budget (noise powers in LSB^2) -------------------------------
q = 1 / 12                                    # quantisation noise, LSB^2
allowed = q * (2 ** (2 * (N_BITS - ENOB_TARGET)) - 1)   # extra noise for 0.5 bit loss
share = {"thermal noise (kT/C + comparator)": 0.5, "capacitor mismatch": 0.3,
         "margin (settling, jitter, unknowns)": 0.2}
print("1) ENOB budget: 8.0 -> 7.5 bit")
print(f"   quantisation noise {q:.4f} LSB^2, extra noise allowed {allowed:.4f} LSB^2")
for k, s in share.items():
    print(f"   {k:38s} {s * 100:3.0f} %  -> {np.sqrt(s * allowed):.3f} LSB rms")
thermal_rms = np.sqrt(share["thermal noise (kT/C + comparator)"] * allowed)

# ---- 2. Unit capacitor size ------------------------------------------------
side = np.linspace(0.8, 4, 200)               # um, square MIM cap
area = side ** 2
sigma_u = A_C / side                           # % (Pelgrom: A_C / sqrt(area))
cu = C_AREA * area + C_PERIM * 4 * side        # fF
SIDE = 2.0                                     # um, chosen
CU = C_AREA * SIDE ** 2 + C_PERIM * 4 * SIDE
SIG_U = A_C / SIDE
C_TOT = 2 ** N_BITS * CU                       # fF, one DAC (single ended)
ktc_rms = np.sqrt(KT / (C_TOT * 1e-15))        # V
print("\n2) Unit capacitor")
print(f"   chosen {SIDE:.1f} x {SIDE:.1f} um MIM -> Cu = {CU:.2f} fF, sigma_u = {SIG_U:.2f} % "
      f"(limit {SIGMA_U_LIMIT} %, margin x{SIGMA_U_LIMIT / SIG_U:.1f})")
print(f"   total DAC cap 256 x Cu = {C_TOT / 1e3:.2f} pF")
print(f"   kT/C noise = {ktc_rms * 1e6:.0f} uV rms = {ktc_rms / LSB:.3f} LSB")

# ---- 3. Comparator specs ---------------------------------------------------
comp_rms = np.sqrt(thermal_rms ** 2 - (ktc_rms / LSB) ** 2)
OFFSET_MAX = 3.0                               # LSB, 3 sigma, keeps ADC far from clipping
print("\n3) Comparator")
print(f"   input noise <= {comp_rms:.2f} LSB rms = {comp_rms * LSB * 1e3:.2f} mV rms")
print(f"   offset <= {OFFSET_MAX:.0f} LSB (3 sigma) = {OFFSET_MAX * LSB * 1e3:.0f} mV, "
      f"sigma <= {OFFSET_MAX / 3 * LSB * 1e3:.1f} mV (no ENOB loss up to 6 LSB)")

# ---- 4. Timing at 1 MS/s ---------------------------------------------------
T = 1 / FS
t_sample = 0.25 * T
t_bit = (T - t_sample) / (N_BITS + 1)          # 8 bits + 1 slot for logic and margin
t_dac = 0.6 * t_bit
t_comp = 0.4 * t_bit
n_tau = np.log(2 ** (N_BITS + 1))              # settle to 0.5 LSB
r_sw = t_sample / n_tau / (C_TOT * 1e-15)
r_msb = t_dac / n_tau / (128 * CU * 1e-15)
print("\n4) Timing")
print(f"   sampling {t_sample * 1e9:.0f} ns, then {N_BITS}+1 cycles of {t_bit * 1e9:.0f} ns "
      f"(internal clock about {1 / t_bit / 1e6:.0f} MHz)")
print(f"   per cycle: DAC settling {t_dac * 1e9:.0f} ns, comparator decision {t_comp * 1e9:.0f} ns")
print(f"   settling to 0.5 LSB needs {n_tau:.1f} time constants")
print(f"   sampling switch Ron <= {r_sw / 1e3:.1f} kOhm, MSB DAC switch Ron <= {r_msb / 1e3:.1f} kOhm")

# ---- 5. Check: all errors at their spec limits together, 100 chips ----------
rng = np.random.default_rng(3)
enob, dnl, inl = [], [], []
for k in range(100):
    off = rng.normal(0, OFFSET_MAX / 3) * LSB
    adc = SarAdc(cap_weights=mismatched_caps(N_BITS, SIG_U / 100, rng), comp_offset=off,
                 comp_noise=comp_rms * LSB, sample_noise=ktc_rms, seed=k)
    enob.append(fft_metrics(adc.convert_array(sine_input(adc, 4096, 127, 0.95)), 127)["enob"])
    r = dnl_inl(ramp_codes(adc, 1024), N_BITS)   # many hits average out the noise
    dnl.append(np.abs(r["dnl"]).max()); inl.append(np.abs(r["inl"]).max())
enob, dnl, inl = map(np.array, (enob, dnl, inl))
print("\n5) Check with all errors at spec (100 chips)")
print(f"   ENOB  median {np.median(enob):.2f}, worst {enob.min():.2f}, "
      f"chips >= {ENOB_TARGET}: {np.sum(enob >= ENOB_TARGET)}/100")
print(f"   |DNL| 95 % {np.percentile(dnl, 95):.2f} LSB, |INL| 95 % {np.percentile(inl, 95):.2f} LSB")

# ---- plots -----------------------------------------------------------------
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "images")
fig, ax = plt.subplots(figsize=(8, 4))
for a in (0.5, 1.0, 2.0):
    ax.plot(side, a / side, label=f"A_C = {a} %um" + (" (assumed)" if a == A_C else ""))
ax.axhline(SIGMA_U_LIMIT, color="red", ls=":", label=f"Limit {SIGMA_U_LIMIT} % (DNL < 0.5 LSB)")
ax.plot(SIDE, SIG_U, "k*", ms=14, label=f"Chosen: {SIDE} um, Cu = {CU:.1f} fF")
ax2 = ax.twiny()
ax2.set_xlim(ax.get_xlim())
ticks = [1, 1.5, 2, 2.5, 3, 3.5, 4]
ax2.set_xticks(ticks)
ax2.set_xticklabels([f"{C_AREA * t * t + C_PERIM * 4 * t:.1f}" for t in ticks])
ax2.set_xlabel("Unit capacitance Cu (fF)")
ax.set(xlabel="MIM unit cap side length (um)", ylabel="Unit cap mismatch sigma (%)", ylim=(0, 3))
ax.grid(alpha=0.3); ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig(os.path.join(out, "model_08_unit_cap_choice.png"), dpi=120)

fig, ax = plt.subplots(1, 3, figsize=(12, 3.6))
ax[0].hist(enob, bins=15); ax[0].axvline(ENOB_TARGET, color="red", ls=":")
ax[0].set(xlabel="ENOB (bit)", ylabel="Chips", title="ENOB, 100 chips")
ax[1].hist(dnl, bins=15, color="tab:green"); ax[1].axvline(0.5, color="red", ls=":")
ax[1].set(xlabel="max |DNL| (LSB)", title="DNL")
ax[2].hist(inl, bins=15, color="tab:orange"); ax[2].axvline(1.0, color="red", ls=":")
ax[2].set(xlabel="max |INL| (LSB)", title="INL")
fig.suptitle("All errors at their spec limits: Cu 6.3 fF, comparator noise, kT/C, offset")
fig.tight_layout(); fig.savefig(os.path.join(out, "model_09_spec_check.png"), dpi=120)
print("\nsaved model_08_unit_cap_choice.png and model_09_spec_check.png in docs/images")
