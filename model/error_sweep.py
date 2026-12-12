"""Part 1.4: add one error at a time and see how much ENOB, DNL and INL suffer.

1. Sampling noise (kT/C)      2. Comparator noise
3. Comparator offset          4. Capacitor mismatch (Monte Carlo, 100 chips per point)
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sar_adc import SarAdc, mismatched_caps
from metrics import sine_input, fft_metrics, ramp_codes, dnl_inl

N, CYCLES, MC_RUNS = 4096, 127, 100
ideal = SarAdc()
LSB = ideal.vref / 2 ** ideal.n_bits
KT = 1.380649e-23 * 300                   # Boltzmann constant x 300 K
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "images")
os.makedirs(out, exist_ok=True)


def enob(adc, amplitude=0.99):
    return fft_metrics(adc.convert_array(sine_input(adc, N, CYCLES, amplitude)), CYCLES)["enob"]


# 1 + 2: noise sweeps (in LSB rms)
noise_lsb = np.array([0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.7, 1.0])
enob_sample = [enob(SarAdc(sample_noise=s * LSB, seed=1)) for s in noise_lsb]
enob_comp = [enob(SarAdc(comp_noise=s * LSB, seed=1)) for s in noise_lsb]
print("1+2) Noise sweep")
print(" noise (LSB rms) | noise (mV rms) | ENOB sampling | ENOB comparator | C for kT/C (fF)")
for s, a, b in zip(noise_lsb, enob_sample, enob_comp):
    c = KT / (s * LSB) ** 2 * 1e15 if s > 0 else float("inf")
    print(f"      {s:4.1f}      |     {s * LSB * 1e3:5.2f}      |     {a:5.2f}     |      {b:5.2f}      | {c:8.2f}")

# 3: offset sweep (amplitude 0.95 leaves about 6 LSB headroom at each end)
offset_lsb = np.array([0, 1, 2, 4, 6, 8, 12, 16])
enob_off = [enob(SarAdc(comp_offset=o * LSB), amplitude=0.95) for o in offset_lsb]
print("\n3) Offset sweep (sine at 95 % of full scale)")
for o, e in zip(offset_lsb, enob_off):
    print(f"   offset {o:4.0f} LSB ({o * LSB * 1e3:5.1f} mV): ENOB {e:5.2f}")

# 4: capacitor mismatch, Monte Carlo
sigma_unit = np.array([0.005, 0.01, 0.02, 0.03, 0.05, 0.07, 0.10])
rng = np.random.default_rng(42)
mc = []
print(f"\n4) Unit cap mismatch, {MC_RUNS} random chips per point")
print(" sigma_u | ENOB median | ENOB worst 5 % | |DNL| 95 % | |INL| 95 % | chips with missing codes")
for su in sigma_unit:
    e, d, i, miss = [], [], [], 0
    for _ in range(MC_RUNS):
        adc = SarAdc(cap_weights=mismatched_caps(8, su, rng))
        e.append(enob(adc))
        r = dnl_inl(ramp_codes(adc, hits_per_code=32), 8)
        d.append(np.abs(r["dnl"]).max())
        i.append(np.abs(r["inl"]).max())
        miss += r["missing_codes"] > 0
    row = (np.median(e), np.percentile(e, 5), np.percentile(d, 95), np.percentile(i, 95), miss)
    mc.append(row)
    print(f"  {su * 100:4.1f} % |    {row[0]:5.2f}    |     {row[1]:5.2f}      |   {row[2]:5.2f}    |   {row[3]:5.2f}    |   {miss:3d} / {MC_RUNS}")
mc = np.array(mc)

# Plots
fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(noise_lsb, enob_sample, "o-", label="Sampling noise (kT/C)")
ax.plot(noise_lsb, enob_comp, "s--", label="Comparator noise")
ax.axhline(7.5, color="gray", ls=":", label="Target ENOB 7.5")
ax.set(xlabel="Noise (LSB rms, 1 LSB = 4.69 mV)", ylabel="ENOB (bit)", title="ENOB versus noise")
ax.grid(alpha=0.3); ax.legend()
fig.tight_layout(); fig.savefig(os.path.join(out, "model_04_noise_sweep.png"), dpi=120)

fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(offset_lsb, enob_off, "o-")
ax.axvline(0.05 * 0.6 / LSB, color="gray", ls=":", label="Headroom of a 95 % sine")
ax.set(xlabel="Comparator offset (LSB)", ylabel="ENOB (bit)", ylim=(0, 8.5),
       title="ENOB versus comparator offset: harmless until the signal clips")
ax.grid(alpha=0.3); ax.legend()
fig.tight_layout(); fig.savefig(os.path.join(out, "model_05_offset_sweep.png"), dpi=120)

fig, ax = plt.subplots(1, 2, figsize=(11, 4))
x = sigma_unit * 100
ax[0].plot(x, mc[:, 0], "o-", label="Median chip")
ax[0].plot(x, mc[:, 1], "s--", label="Worst 5 % of chips")
ax[0].axhline(7.5, color="gray", ls=":", label="Target 7.5")
ax[0].set(xlabel="Unit cap mismatch sigma (%)", ylabel="ENOB (bit)", title="ENOB versus cap mismatch")
ax[1].plot(x, mc[:, 2], "o-", label="|DNL| (95 % of chips below)")
ax[1].plot(x, mc[:, 3], "s--", label="|INL| (95 % of chips below)")
ax[1].axhline(0.5, color="gray", ls=":", label="DNL target 0.5 LSB")
ax[1].axhline(1.0, color="gray", ls="-.", label="INL target 1 LSB")
ax[1].set(xlabel="Unit cap mismatch sigma (%)", ylabel="LSB", title="Linearity versus cap mismatch")
for a in ax:
    a.grid(alpha=0.3); a.legend(fontsize=8)
fig.tight_layout(); fig.savefig(os.path.join(out, "model_06_mismatch_sweep.png"), dpi=120)

# One example chip at 3 % mismatch, to see what mismatch looks like
adc = SarAdc(cap_weights=mismatched_caps(8, 0.03, np.random.default_rng(7)))
r = dnl_inl(ramp_codes(adc), 8)
fig, ax = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
ax[0].plot(r["codes"], r["dnl"], lw=1)
ax[0].set(ylabel="DNL (LSB)", title="One random chip, 3 % unit cap mismatch")
ax[1].plot(r["codes"], r["inl"], lw=1, color="tab:orange")
ax[1].set(ylabel="INL (LSB)", xlabel="Output code")
for a in ax:
    a.grid(alpha=0.3)
fig.tight_layout(); fig.savefig(os.path.join(out, "model_07_dnl_inl_mismatch_example.png"), dpi=120)
print("\nsaved model_04 to model_07 plots in docs/images")
