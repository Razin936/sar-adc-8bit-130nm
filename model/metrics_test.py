"""Part 1.3 check: the ideal model should give ENOB about 8 and DNL = INL = 0."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sar_adc import SarAdc
from metrics import sine_input, fft_metrics, ramp_codes, dnl_inl

adc = SarAdc()
N, CYCLES = 4096, 127

# FFT test
codes = adc.convert_array(sine_input(adc, N, CYCLES))
f = fft_metrics(codes, CYCLES)
print(f"SNDR = {f['sndr']:.2f} dB   (ideal 8 bit: 49.92 dB)")
print(f"SFDR = {f['sfdr']:.2f} dB")
print(f"ENOB = {f['enob']:.2f} bit")

# Ramp histogram test
r = dnl_inl(ramp_codes(adc), adc.n_bits)
print(f"DNL  = {r['dnl'].min():+.3f} .. {r['dnl'].max():+.3f} LSB")
print(f"INL  = {r['inl'].min():+.3f} .. {r['inl'].max():+.3f} LSB")
print(f"missing codes = {r['missing_codes']}")

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "images")
os.makedirs(out, exist_ok=True)

fig, ax = plt.subplots(figsize=(9, 4))
bins = np.arange(len(f["spectrum_dbc"]))
ax.plot(bins / N, f["spectrum_dbc"], lw=0.8)
ax.set(xlabel="Frequency (fraction of sample rate)", ylabel="Power (dBc)",
       ylim=(-130, 5), title=f"Ideal 8-bit SAR ADC, FFT of a sine ({N} points)")
ax.text(0.33, -40, f"SNDR = {f['sndr']:.1f} dB\nSFDR = {f['sfdr']:.1f} dB\nENOB = {f['enob']:.2f} bit",
        bbox=dict(facecolor="white", alpha=0.9))
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(out, "model_02_fft_ideal.png"), dpi=120)

fig, ax = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
ax[0].plot(r["codes"], r["dnl"], lw=1)
ax[0].set(ylabel="DNL (LSB)", ylim=(-1, 1), title="Ideal 8-bit SAR ADC, ramp histogram test")
ax[1].plot(r["codes"], r["inl"], lw=1, color="tab:orange")
ax[1].set(ylabel="INL (LSB)", ylim=(-1, 1), xlabel="Output code")
for a in ax:
    a.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(out, "model_03_dnl_inl_ideal.png"), dpi=120)
print("saved model_02_fft_ideal.png and model_03_dnl_inl_ideal.png in docs/images")
