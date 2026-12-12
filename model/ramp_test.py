"""Part 1.2 check: slow ramp 0 to vref gives a clean staircase, codes 0 to 255."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")            # save plots to files, no window needed
import matplotlib.pyplot as plt
from sar_adc import SarAdc

adc = SarAdc()
vin = np.linspace(0, adc.vref, 20001, endpoint=False)
codes = adc.convert_array(vin)

lsb = adc.vref / 2 ** adc.n_bits
print(f"LSB = {lsb * 1e3:.3f} mV")
print(f"codes from {codes.min()} to {codes.max()}, distinct codes: {len(np.unique(codes))}")
print(f"monotonic: {bool(np.all(np.diff(codes) >= 0))}")
for v in [0.0, 0.3, 0.6, 0.9, 1.1999]:
    print(f"vin = {v:.4f} V -> code {adc.convert(v)}")

out = os.path.join(os.path.dirname(__file__), "..", "docs", "images")
os.makedirs(out, exist_ok=True)
fig, ax = plt.subplots(1, 2, figsize=(11, 4))
ax[0].plot(vin, codes, lw=1)
ax[0].set(xlabel="Input voltage (V)", ylabel="Output code", title="Ideal 8-bit SAR ADC: full range")
ax[0].grid(alpha=0.3)
m = vin < 8 * lsb
ax[1].plot(vin[m] * 1e3, codes[m], lw=1.5)
ax[1].set(xlabel="Input voltage (mV)", ylabel="Output code", title="Zoom: first 8 codes (1 LSB = 4.69 mV)")
ax[1].grid(alpha=0.3)
fig.tight_layout()
path = os.path.join(out, "model_01_ideal_staircase.png")
fig.savefig(path, dpi=120)
print("saved", os.path.normpath(path))
