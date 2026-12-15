"""Step 4.7: the complete transistor-level ADC over process corners and temperature.

Runs the same sine test as top/adc_tests.py (1024 conversions, 479.5 kHz, -1 dBFS)
at the corners where a block was weakest in Step 3:
  ss -40 C  slowest comparator (3.4 ns worst decision) and highest switch Ron
  ss 125 C  slowest DAC bit switches (15.5 ns worst settling)
  ff -40 C  fastest devices, largest kickback and charge injection
  ff 125 C  highest leakage of the held charge
  sf 27 C, fs 27 C  skewed NMOS / PMOS
(tt 27 C comes from 4.5: top/results/sine_tt_27.npz)
Each corner takes about 6 to 10 minutes on 8 cores. Codes are saved in
top/results/sine_<corner>_<temp>.npz, so a corner that is already done is skipped
when the script is started again.

Saves docs/images/adc_05_corners.png.

Usage (from the project root): python3 top/adc_corners.py
"""
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "top"))
import adc_tests as A                      # noqa: E402

CORNERS = [("tt", 27), ("ss", -40), ("ss", 125), ("ff", -40), ("ff", 125), ("sf", 27), ("fs", 27)]


def main():
    if not A.SO.exists():
        sys.exit("top/sar_ctrl.so is missing: run python3 top/cosim_check.py first")
    rows = []
    with ProcessPoolExecutor() as ex:
        for corner, temp in CORNERS:
            f = A.RES / f"sine_{corner}_{temp}.npz"
            if f.exists():
                codes, note = np.load(f)["codes"], "saved earlier"
            else:
                t0 = time.time()
                codes, nseg, retr = A.collect("sine", A.N_SINE, corner, temp, ex)
                np.savez(f, codes=codes, fin=A.FIN, amp=A.AMP)
                note = f"{retr} retries, {time.time() - t0:.0f} s"
            m = A.fft_metrics(codes, A.CYC)
            rows.append((corner, temp, m["sndr"], m["sfdr"], m["enob"], int(codes.min()), int(codes.max())))
            print(f"{corner} {temp:4d} C: SNDR {m['sndr']:6.2f} dB, SFDR {m['sfdr']:6.2f} dB, "
                  f"ENOB {m['enob']:.2f} bit, codes {codes.min()} to {codes.max()}  ({note})", flush=True)

    worst = min(rows, key=lambda r: r[4])
    print(f"\nworst corner: {worst[0]} {worst[1]} C, ENOB {worst[4]:.2f} bit (spec 7.5 bit); "
          f"ideal 8-bit converter at -1 dBFS: 7.86 bit")
    fig, ax = plt.subplots(figsize=(9, 4))
    labels = [f"{r[0]}\n{r[1]} C" for r in rows]
    ax.bar(labels, [r[4] for r in rows], color=["tab:green" if r[4] >= 7.5 else "tab:red" for r in rows])
    ax.axhline(7.5, color="r", ls=":", label="spec 7.5 bit")
    ax.axhline(7.86, color="gray", ls="--", label="ideal 8 bit at -1 dBFS")
    for i, r in enumerate(rows):
        ax.text(i, r[4] + 0.03, f"{r[4]:.2f}", ha="center", fontsize=8)
    ax.set(ylabel="ENOB (bit)", ylim=(6.5, 8.2),
           title="Transistor-level ADC over corners (479.5 kHz sine, -1 dBFS)")
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout(); fig.savefig(A.OUT / "adc_05_corners.png", dpi=120)
    print("saved adc_05_corners.png in docs/images")


if __name__ == "__main__":
    main()
