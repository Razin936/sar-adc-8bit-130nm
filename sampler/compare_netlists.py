"""Check the hand-drawn Xschem schematic against the simulated netlist.

Compares every transistor (model, drain, gate, source, body, W, L, ng, m) and
every capacitor (two nodes, value) of the reference subcircuit with the netlist
that Xschem writes from the schematic.

Usage (from the project root):
  xschem -x -n -s -q -o sampler/simulations sampler/bootstrap.sch
  python3 sampler/compare_netlists.py
  python3 sampler/compare_netlists.py REF.spice XSCHEM_NETLIST.spice   (other blocks)
  e.g. python3 sampler/compare_netlists.py dac/cdac.spice dac/simulations/cdac.spice

MIM capacitors written as subcircuits (XC... cap_cmim w= l= m=) are compared by
their two nodes in order (PLUS, MINUS), W, L and m.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REF = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "sampler" / "bootstrap.spice"
SCH = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT / "sampler" / "simulations" / "bootstrap.spice"
SI = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "meg": 1e6}


def number(text):
    m = re.fullmatch(r"([-+0-9.eE]+)(meg|[fpnumk])?", text.strip().lower())
    if not m:
        return text.strip().lower()
    return round(float(m.group(1)) * SI.get(m.group(2) or "", 1), 21)


def read(path):
    """Return {name: (kind, nodes, model, params)} for MOS and C lines."""
    lines, out, defaults = [], {}, {}
    for raw in path.read_text().splitlines():
        raw = raw.split(";")[0].rstrip()
        if raw.startswith("+") and lines:
            lines[-1] += " " + raw[1:]
        else:
            lines.append(raw)
    for line in lines:
        t = line.split()
        if not t or t[0].startswith("*"):
            continue
        if t[0].lower() == ".subckt":
            defaults = dict(p.split("=", 1) for p in t[1:] if "=" in p)
            continue
        name = t[0]
        if name[0] in "Xx" and len(t) >= 4 and t[3].lower().startswith("cap_"):
            key = name[1:].upper()
            params = dict(p.lower().split("=", 1) for p in t[4:] if "=" in p)
            keep = {k: number(params.get(k, "1")) for k in ("w", "l", "m")}
            out[key] = ("mim", tuple(t[1:3]), t[3].lower(), keep)
        elif name[0] in "XxMm" and len(t) >= 6:
            key = re.sub(r"^[Xx]", "", name).upper()
            params = dict(p.lower().split("=", 1) for p in t[6:] if "=" in p)
            keep = {k: number(params.get(k, "1")) for k in ("w", "l", "ng", "m")}
            out[key] = ("mos", tuple(t[1:5]), t[5].lower(), keep)
        elif name[0] in "Cc" and len(t) >= 4:
            val = t[3].strip("{}'")
            val = defaults.get(val, val)
            out[name.upper()] = ("cap", tuple(sorted(t[1:3])), "c", {"value": number(val)})
    return out


def main():
    if not SCH.exists():
        sys.exit(f"{SCH} not found: write the netlist with xschem first (see the top of this file)")
    ref, sch = read(REF), read(SCH)
    ok = 0
    print(f"reference: {REF}\nschematic netlist: {SCH}\n")
    for name, r in ref.items():
        s = sch.get(name)
        if s is None:
            print(f"  {name:5s} MISSING in the schematic")
            continue
        diffs = []
        if r[2] != s[2]:
            diffs.append(f"model {s[2]} (should be {r[2]})")
        if r[1] != s[1]:
            pins = {"mos": ("D", "G", "S", "B"), "mim": ("PLUS", "MINUS")}.get(r[0], ("node", "node"))
            for p, a, b in zip(pins, r[1], s[1]):
                if a != b:
                    diffs.append(f"{p} on {b} (should be {a})")
        for k in r[3]:
            if r[3][k] != s[3].get(k):
                diffs.append(f"{k}={s[3].get(k)} (should be {r[3][k]})")
        if diffs:
            print(f"  {name:5s} DIFFERS: " + "; ".join(diffs))
        else:
            ok += 1
            print(f"  {name:5s} ok   {r[2]:13s} " + " ".join(r[1]))
    extra = [n for n in sch if n not in ref]
    for n in extra:
        print(f"  {n:5s} EXTRA in the schematic (not in the reference)")
    print(f"\n{ok} of {len(ref)} devices match" + ("" if not extra else f", {len(extra)} extra"))
    print("PASS" if ok == len(ref) and not extra else "FAIL")


if __name__ == "__main__":
    main()
