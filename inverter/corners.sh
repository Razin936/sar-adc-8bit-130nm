#!/usr/bin/env bash
# Inverter corner sweep: runs the transient and DC testbenches
# in the ss, tt and ff process corners at -40, 27 and 125 C.
# Usage (Linux terminal in the container):
#   cd /foss/designs/sar-adc-8bit-130nm/inverter
#   bash corners.sh
# Needs: both testbenches netlisted once in Xschem (Netlist button).

SIM="$(pwd)/simulations"
OUT="$(pwd)/corner_results.md"

# Copy a netlist and switch it to another corner and temperature.
make_netlist() {  # $1 testbench, $2 corner, $3 temperature
  local src="$SIM/$1.spice"
  local dst="$SIM/$1_$2_$3.spice"
  sed -e "s/mos_tt/mos_$2/" \
      -e "s/^\.param temp=27.*/.param temp=$3\n.option temp=$3/" \
      "$src" > "$dst"
  echo "$dst"
}

# Read one value ("name = value") from an ngspice output file.
value() {  # $1 name, $2 file with ngspice output
  awk -v n="$1" '$1==n && $2=="=" {print $3; exit}' "$2"
}

echo "| Corner | Temp (C) | tpHL (ps) | tpLH (ps) | tpd (ps) | VM (V) | NML (V) | NMH (V) |" > "$OUT"
echo "|--------|----------|-----------|-----------|----------|--------|---------|---------|" >> "$OUT"

for corner in ss tt ff; do
  for temp in -40 27 125; do
    tran=$(make_netlist inverter_tb "$corner" "$temp")
    dc=$(make_netlist inverter_dc_tb "$corner" "$temp")
    (cd "$SIM" && ngspice -b "$tran" > "$tran.log" 2>&1)
    (cd "$SIM" && ngspice -b "$dc" > "$dc.log" 2>&1)
    tphl=$(value tphl "$tran.log"); tplh=$(value tplh "$tran.log"); tpd=$(value tpd "$tran.log")
    vm=$(value vm "$dc.log"); nml=$(value nml "$dc.log"); nmh=$(value nmh "$dc.log")
    awk -v c="$corner" -v t="$temp" -v a="$tphl" -v b="$tplh" -v d="$tpd" \
        -v m="$vm" -v l="$nml" -v h="$nmh" \
        'BEGIN {printf "| %s | %s | %.1f | %.1f | %.1f | %.3f | %.3f | %.3f |\n", c, t, a*1e12, b*1e12, d*1e12, m, l, h}' >> "$OUT"
    echo "done: $corner $temp C"
  done
done

echo
cat "$OUT"