"""Part 3.1e check: is the Xschem drawing the same circuit as the simulated netlist?

Compares every transistor of the netlist that Xschem writes from strongarm.sch
(comparator/simulations/strongarm.spice) with comparator/strongarm.spice:
same name, same model, same drain / gate / source / body nets, same W, L, ng, m.

Usage: python3 comparator/compare_netlists.py
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCALE = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "meg": 1e6}


def number(text):
    m = re.fullmatch(r"([-+0-9.eE]+)(meg|[fpnumk])?", text.strip().lower())
    if not m:
        return text.strip()
    return round(float(m.group(1)) * SCALE.get(m.group(2) or "", 1.0), 15)


def transistors(path):
    lines, out = [], {}
    for raw in Path(path).read_text().splitlines():          # join "+" continuation lines
        if raw.startswith("+") and lines:
            lines[-1] += " " + raw[1:]
        else:
            lines.append(raw)
    for line in lines:
        tok = line.split()
        if not tok or not tok[0].upper().startswith("XM"):
            continue
        name, d, g, s, b, model = tok[:6]
        params = dict(t.split("=", 1) for t in tok[6:] if "=" in t)
        out[name.upper()] = {
            "model": model, "d": d, "g": g, "s": s, "b": b,
            **{k: number(params.get(k, "1")) for k in ("w", "l", "ng", "m")},
        }
    return out


ref_file = HERE / "strongarm.spice"
sch_file = HERE / "simulations" / "strongarm.spice"
if not sch_file.exists():
    sys.exit(f"{sch_file} not found: open strongarm.sch in Xschem and click Netlist first")

ref, sch = transistors(ref_file), transistors(sch_file)
print(f"simulated netlist: {len(ref)} transistors, Xschem schematic: {len(sch)} transistors\n")
errors = 0
for name in sorted(set(ref) | set(sch), key=lambda n: int(n[2:])):
    if name not in sch:
        print(f"{name:5s} MISSING in the schematic"); errors += 1; continue
    if name not in ref:
        print(f"{name:5s} EXTRA in the schematic (not in strongarm.spice)"); errors += 1; continue
    diff = [f"{k}: drawn {sch[name][k]} / netlist {ref[name][k]}"
            for k in ref[name] if sch[name][k] != ref[name][k]]
    if diff:
        errors += 1
        print(f"{name:5s} DIFFERENT  " + "; ".join(diff))
    else:
        r = ref[name]
        print(f"{name:5s} ok  {r['model']:13s} D={r['d']:5s} G={r['g']:5s} S={r['s']:5s} B={r['b']:4s} "
              f"W={r['w'] * 1e6:g}u L={r['l'] * 1e6:g}u")
print("\nPASS: the schematic matches the simulated netlist" if errors == 0
      else f"\nFAIL: {errors} transistor(s) differ")
