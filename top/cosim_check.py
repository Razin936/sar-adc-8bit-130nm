"""Step 4.3: run the real SAR logic inside ngspice (d_cosim) with an ideal
differential DAC and comparator, and compare the codes with model/diff_sar.py.

1. Builds top/sar_ctrl.so from top/sar_ctrl.v and rtl/sar_logic.v with ngspice's
   vlnggen script (Verilator), if it is missing or older than the Verilog.
2. Runs top/cosim_ideal.cir for several differential inputs and reads the code of
   the second conversion (2.2 us).
3. Compares with the Python model of the same architecture.

Usage (from the project root): python3 top/cosim_check.py
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOP = ROOT / "top"
sys.path.insert(0, str(ROOT / "model"))
from diff_sar import DiffSarAdc            # noqa: E402

SRC = [TOP / "sar_ctrl.v", ROOT / "rtl" / "sar_logic.v"]
SO = TOP / "sar_ctrl.so"
INPUTS = [-1.1, -0.61, -0.013, 0.29, 0.77, 1.07]


def build():
    if SO.exists() and SO.stat().st_mtime > max(s.stat().st_mtime for s in SRC):
        print(f"{SO.name} is up to date")
        return
    print("building sar_ctrl.so with vlnggen (Verilator), about a minute ...")
    r = subprocess.run(["ngspice", "vlnggen", "sar_ctrl.v", "../rtl/sar_logic.v"],
                       cwd=TOP, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if not SO.exists():
        print(r.stdout[-3000:], r.stderr[-3000:])
        sys.exit("build failed")
    print("built", SO.name)


def run(vd):
    deck = (TOP / "cosim_ideal.cir").read_text()
    deck = re.sub(r"^\.param vd=.*$", f".param vd={vd}", deck, flags=re.M)
    tmp = TOP / "cosim_run.cir"
    tmp.write_text(deck)
    r = subprocess.run(["ngspice", "-b", tmp.name], cwd=TOP, capture_output=True, text=True)
    m = re.search(r"^code2\s*=\s*([-+0-9.eE]+)", r.stdout, re.M)
    if not m:
        print(r.stdout[-2000:], r.stderr[-2000:])
        sys.exit(f"no code for vd = {vd}")
    return int(round(float(m.group(1))))


def main():
    build()
    model = DiffSarAdc()
    ok = 0
    print("\n vd (V)  | Verilog in ngspice | Python model")
    for vd in INPUTS:
        c_sim = run(vd)
        c_mod = model.convert(0.6 + vd / 2, 0.6 - vd / 2)
        ok += c_sim == c_mod
        print(f" {vd:+6.3f}  | {c_sim:18d} | {c_mod:12d}" + ("" if c_sim == c_mod else "   DIFFERENT"))
    print(f"\n{ok} of {len(INPUTS)} codes match")
    (TOP / "cosim_run.cir").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
