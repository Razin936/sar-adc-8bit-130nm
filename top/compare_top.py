"""Step 4.9: check the Xschem top-level schematic of the analog core against the
reference netlist top/adc_core.spice.

The top level is made of block instances (subcircuit calls), not transistors.
Pins of a block can be in any order in a symbol (the DAC symbol lists them
unsorted), so every instance is compared pin by pin by NAME: for each instance
the block type and, for every block pin, the net it is connected to. The pin
names come from the .subckt lines (block files for the reference, the
subcircuits Xschem writes into its netlist for the schematic).

Usage (from the project root):
  xschem -x -n -s -q -o top/simulations top/adc_core.sch
  python3 top/compare_top.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "top" / "adc_core.spice"
BLOCKS = [ROOT / "sampler" / "bootstrap.spice", ROOT / "dac" / "cdac.spice",
          ROOT / "comparator" / "strongarm.spice"]
SCH = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "top" / "simulations" / "adc_core.spice"


def lines(path):
    out = []
    for raw in path.read_text().splitlines():
        raw = raw.split(";")[0].rstrip()
        if raw.startswith("+") and out:
            out[-1] += " " + raw[1:]
        else:
            out.append(raw)
    return [l for l in out if l.strip() and not l.lstrip().startswith("*")]


def subckt_pins(paths):
    """{block name: [pin names in order]} from .subckt lines."""
    pins = {}
    for p in paths:
        for l in lines(p):
            t = l.split()
            if t[0].lower() == ".subckt":
                pins[t[1].lower()] = [x.lower() for x in t[2:] if "=" not in x]
    return pins


def instances(path, pins, top_only):
    """{instance name: (block, {pin: net})} for X lines that call a known block.
    top_only: ignore lines inside .subckt ... .ends (the blocks' own contents)."""
    inst, depth = {}, 0
    for l in lines(path):
        t = l.split()
        key = t[0].lower()
        if key == ".subckt":
            depth += 1
            if not top_only or t[1].lower() == "adc_core":
                depth -= 1 if t[1].lower() == "adc_core" else 0
            continue
        if key.startswith(".ends"):
            depth = max(depth - 1, 0)
            continue
        if depth > 0 or not key.startswith("x"):
            continue
        args = [x for x in t[1:] if "=" not in x]
        block = args[-1].lower()
        if block not in pins:
            continue
        nets = [x.lower() for x in args[:-1]]
        inst[key[1:] if key.startswith("x") else key] = (block, dict(zip(pins[block], nets)))
    return inst


def main():
    if not SCH.exists():
        sys.exit(f"{SCH} not found: write the netlist with xschem first (see the top of this file)")
    ref_pins = subckt_pins(BLOCKS)
    sch_pins = subckt_pins([SCH])
    ref = instances(REF, ref_pins, top_only=False)
    sch = instances(SCH, {**ref_pins, **sch_pins}, top_only=True)
    print(f"reference: {REF}\nschematic netlist: {SCH}\n")
    ok = 0
    for name, (block, conn) in ref.items():
        s = sch.get(name)
        if s is None:
            print(f"  X{name.upper():5s} MISSING in the schematic (expected a {block})")
            continue
        diffs = []
        if s[0] != block:
            diffs.append(f"block {s[0]} (should be {block})")
        for pin, net in conn.items():
            got = s[1].get(pin)
            if got != net:
                diffs.append(f"pin {pin} on {got} (should be {net})")
        if diffs:
            print(f"  X{name.upper():5s} DIFFERS: " + "; ".join(diffs))
        else:
            ok += 1
            print(f"  X{name.upper():5s} ok   {block:10s} " + " ".join(f"{p}={n}" for p, n in conn.items()))
    extra = [n for n in sch if n not in ref]
    for n in extra:
        print(f"  X{n.upper():5s} EXTRA in the schematic")
    print(f"\n{ok} of {len(ref)} blocks match" + (f", {len(extra)} extra" if extra else ""))
    print("PASS" if ok == len(ref) and not extra else "FAIL")


if __name__ == "__main__":
    main()
