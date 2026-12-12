"""ADC metrics (part 1.3): FFT test (SNDR, SFDR, ENOB) and ramp histogram test (DNL, INL).

The same functions are reused later on transistor-level simulation results and on
codes measured with the hardware test bench.
"""
import numpy as np


def sine_input(adc, n=4096, cycles=127, amplitude=0.99):
    """Coherent sine: exactly `cycles` periods in `n` samples (cycles is prime,
    so every sample hits a different phase). No window is needed then."""
    t = np.arange(n)
    mid = adc.vref / 2
    return mid + amplitude * mid * np.sin(2 * np.pi * cycles * t / n)


def fft_metrics(codes, cycles):
    """SNDR, SFDR and ENOB from output codes of a coherent sine test."""
    x = np.asarray(codes, dtype=float)
    x = x - x.mean()                               # remove DC
    spec = np.abs(np.fft.rfft(x)) ** 2             # power per FFT bin
    spec[0] = 0
    p_signal = spec[cycles]
    p_noise_dist = spec.sum() - p_signal           # all other bins
    sndr = 10 * np.log10(p_signal / p_noise_dist)
    spur = np.delete(spec, [0, cycles]).max()      # largest unwanted tone
    sfdr = 10 * np.log10(p_signal / spur)
    enob = (sndr - 1.76) / 6.02
    db = 10 * np.log10(spec / p_signal + 1e-20)    # spectrum in dB relative to signal (dBc)
    return {"sndr": sndr, "sfdr": sfdr, "enob": enob, "spectrum_dbc": db}


def ramp_codes(adc, hits_per_code=64, overrange_lsb=8):
    """Slow ramp, `hits_per_code` samples per ideal code. The ramp starts
    `overrange_lsb` below 0 V and ends the same amount above vref, so an offset
    cannot cut off the first or last inner code (those would show fake DNL)."""
    lsb = adc.vref / 2 ** adc.n_bits
    k = np.arange(-overrange_lsb * hits_per_code, (2 ** adc.n_bits + overrange_lsb) * hits_per_code)
    vin = k * lsb / hits_per_code
    return adc.convert_array(vin)


def dnl_inl(codes, n_bits):
    """Histogram method: a wide code gets more ramp samples, a narrow one fewer.
    End codes 0 and 2^N - 1 are excluded (they are open at one side)."""
    hist = np.bincount(codes, minlength=2 ** n_bits).astype(float)
    inner = hist[1:-1]
    dnl = inner / inner.mean() - 1                 # in LSB, for codes 1 .. 2^N - 2
    inl = np.cumsum(dnl)
    inl = inl - np.linspace(inl[0], inl[-1], len(inl))   # endpoint fit
    missing = int(np.sum(hist[1:-1] == 0))
    return {"codes": np.arange(1, 2 ** n_bits - 1), "dnl": dnl, "inl": inl,
            "missing_codes": missing}
