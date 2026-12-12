"""Behavioural model of an N-bit SAR ADC (binary search with a capacitor DAC).

Part 1.2: ideal model. The error parameters (cap mismatch, comparator offset
and noise, sampling noise) are already in the interface, so parts 1.4 and 1.5
reuse this file without changes.
"""
import numpy as np


class SarAdc:
    def __init__(self, n_bits=8, vref=1.2, cap_weights=None,
                 comp_offset=0.0, comp_noise=0.0, sample_noise=0.0, seed=None):
        self.n_bits = n_bits
        self.vref = vref
        # Binary capacitor array in unit caps: MSB 128, ..., LSB 1, plus 1 dummy.
        # The dummy makes the total 2^N units, so 1 LSB = vref / 2^N.
        if cap_weights is None:
            cap_weights = [2 ** (n_bits - 1 - i) for i in range(n_bits)] + [1]
        self.caps = np.asarray(cap_weights, dtype=float)
        self.c_total = self.caps.sum()
        self.comp_offset = comp_offset      # V, fixed comparator offset
        self.comp_noise = comp_noise        # V rms, new random value per decision
        self.sample_noise = sample_noise    # V rms, kT/C noise added when sampling
        self.rng = np.random.default_rng(seed)

    def dac(self, bits):
        """DAC voltage for a list of bits (1 = cap connected to vref)."""
        on = np.dot(bits, self.caps[:self.n_bits])
        return self.vref * on / self.c_total

    def convert(self, vin):
        """Convert one input voltage to an output code (0 to 2^N - 1)."""
        v = vin + self.sample_noise * self.rng.standard_normal()
        bits = np.zeros(self.n_bits)
        for i in range(self.n_bits):          # MSB first
            bits[i] = 1                       # guess: set this bit
            vdac = self.dac(bits)
            noise = self.comp_noise * self.rng.standard_normal()
            if v + self.comp_offset + noise < vdac:
                bits[i] = 0                   # guess too high: clear the bit
        code = int(np.dot(bits, 2 ** np.arange(self.n_bits - 1, -1, -1)))
        return code

    def convert_array(self, vins):
        """Same algorithm as convert(), done for all samples at once (fast)."""
        v = np.asarray(vins, dtype=float)
        v = v + self.sample_noise * self.rng.standard_normal(v.shape)
        bits = np.zeros((v.size, self.n_bits))
        for i in range(self.n_bits):          # MSB first
            bits[:, i] = 1
            vdac = self.vref * (bits @ self.caps[:self.n_bits]) / self.c_total
            noise = self.comp_noise * self.rng.standard_normal(v.shape)
            bits[:, i] = (v + self.comp_offset + noise >= vdac)
        return (bits @ 2 ** np.arange(self.n_bits - 1, -1, -1)).astype(int)


def mismatched_caps(n_bits, sigma_unit, rng):
    """Random capacitor array for Monte Carlo. A cap of w unit caps is built from
    w units, so its absolute error grows with sqrt(w) (errors add like noise)."""
    w = np.array([2 ** (n_bits - 1 - i) for i in range(n_bits)] + [1], dtype=float)
    return w + sigma_unit * np.sqrt(w) * rng.standard_normal(w.size)
