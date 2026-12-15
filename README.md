# 8-bit SAR ADC in 130 nm (IHP SG13G2)
[![tests](https://github.com/Razin936/sar-adc-8bit-130nm/actions/workflows/tests.yml/badge.svg)](https://github.com/Razin936/sar-adc-8bit-130nm/actions/workflows/tests.yml)

An 8-bit successive-approximation (SAR) analog-to-digital converter, designed from scratch in the IHP SG13G2 130 nm open PDK with open-source tools.

## Planned flow
1. Inverter warm-up: full custom flow on the smallest circuit
2. Python system model: noise and mismatch budget
3. SystemVerilog real-number model with cocotb tests
4. Transistor-level blocks: sampling switch, comparator, capacitor DAC
5. SAR logic and full converter simulation
6. Layout with DRC/LVS and post-layout simulation
7. STM32 test bench: ENOB, INL, DNL

## Tools
IIC-OSIC-TOOLS container (JKU Linz): Xschem, ngspice, KLayout, Magic, Netgen, LibreLane, cocotb, with the IHP SG13G2 open PDK.

## Inverter warm-up

The first circuit is a CMOS inverter: the smallest complete circuit, used to learn the full flow (schematic, symbol, testbench, simulation, layout) before the ADC blocks. Inverters later reappear inside the ADC: in the comparator latch, the SAR logic, the capacitor DAC switches and the clock drivers.

### Design

| Device | Type | W | L | Connection |
|--------|------|---|---|------------|
| M1 | sg13_lv_nmos (1.2 V core) | 1 µm | 0.13 µm | source and body to vss |
| M2 | sg13_lv_pmos (1.2 V core) | 2 µm | 0.13 µm | source and body to vdd |

The PMOS is twice as wide as the NMOS because holes are slower than electrons. This balances pull-up and pull-down strength, so the inverter switches close to half the supply (confirmed below with a DC sweep).

![Inverter schematic](docs/images/inverter_01_schematic.png)

The schematic is wrapped in a symbol, so the same block can be reused in testbenches, a ring oscillator and the ADC drivers.

![Inverter symbol](docs/images/inverter_02_symbol.png)

### Testbench

| Element | Value | Purpose |
|---------|-------|---------|
| V1 | 1.2 V | supply (vdd) |
| V2 | pulse 0 to 1.2 V, 50 ps edges, 1 ns high, 2 ns period (500 MHz) | input signal |
| C1 | 10 fF | load, models the next gate |
| Models | `cornerMOSlv.lib mos_tt`, 27 °C | typical transistors, room temperature |
| Analysis | `tran 1p 6n` | 6 ns transient, 1 ps step |

![Inverter testbench](docs/images/inverter_03_testbench.png)

### Results (typical corner, 27 °C)

- **Operating point at t = 0:** in = 0 V, out = 1.2 V. Supply current is about 10⁻¹¹ A, so static power is practically zero (the main reason CMOS is used everywhere).
- **Transient:** the output is the inverse of the input on every edge.
- **Miller kick:** at each input edge the output first moves the wrong way (overshoot to about 1.26 V, undershoot to about −0.05 V). This is the input edge coupling through the gate-drain capacitance, a real physical effect that the IHP models reproduce.

![ngspice run](docs/images/inverter_04_ngspice_run.png)

![Inverter transient, typical corner, 27 °C](docs/images/inverter_05_transient_tt_27C.png)

**Timing, measured with `.meas`** (second edge of each type, so the start-up at t = 0 does not affect the result; delays at 50 % of the supply, 0.6 V; edges from 10 % to 90 %):

| Parameter | Value | Definition |
|-----------|-------|------------|
| t_pHL | 38.5 ps | input rising through 0.6 V to output falling through 0.6 V |
| t_pLH | 36.9 ps | input falling through 0.6 V to output rising through 0.6 V |
| **t_pd** | **37.7 ps** | average of t_pHL and t_pLH |
| t_rise | 44.1 ps | output 0.12 V to 1.08 V |
| t_fall | 39.1 ps | output 1.08 V to 0.12 V |

t_pHL and t_pLH differ by only about 4 %, so the 2:1 PMOS to NMOS width ratio gives well balanced pull-up and pull-down. A first estimate read from the plot (50 to 100 ps) was too high, which shows why delays are measured, not read off a waveform.

![Delay measurement in ngspice](docs/images/inverter_06_delay_meas_tt_27C.png)

### DC transfer curve (typical corner, 27 °C)

A second testbench (`inverter_dc_tb.sch`) sweeps the input slowly from 0 to 1.2 V in 1 mV steps (`dc V2 0 1.2 1m`) and records the output. The slope of the curve (`deriv(v(out))`) gives the points where the gain is −1, which define the valid logic levels.

![DC testbench](docs/images/inverter_07_dc_testbench.png)

| Parameter | Value | Meaning |
|-----------|-------|---------|
| **V_M** | **0.617 V** | switching threshold (out = in); ideal is 0.6 V |
| V_IL | 0.542 V | highest input read as a clean 0 (gain = −1) |
| V_IH | 0.692 V | lowest input read as a clean 1 (gain = −1) |
| V_OH | 1.150 V | output at V_IL |
| V_OL | 0.045 V | output at V_IH |
| **NM_L** | **0.497 V** | noise margin low, V_IL − V_OL (41 % of the supply) |
| **NM_H** | **0.459 V** | noise margin high, V_OH − V_IH (38 % of the supply) |

![Voltage transfer curve](docs/images/inverter_08_vtc_tt_27C.png)

![DC sweep values in ngspice](docs/images/inverter_09_vtc_values_tt_27C.png)

**Reading the results together:** V_M is 17 mV above half the supply, so the PMOS is slightly stronger than the NMOS. The transient result shows the same thing independently: t_pLH (pull-up) is slightly faster than t_pHL (pull-down). The transition region is only 0.15 V wide (V_IH − V_IL), so the inverter has high gain around V_M, the property that makes cross-coupled inverters a good comparator latch in the ADC.

### Process corners and temperature

Real wafers vary, so a design must work in every process corner, not only the typical one. The script `inverter/corners.sh` runs both testbenches in batch mode for 3 process corners (ss = slow NMOS and PMOS, tt = typical, ff = fast) at 3 temperatures (−40, 27, 125 °C), 18 simulations in total. For each run it copies the netlist, swaps the model corner and the temperature with `sed`, runs `ngspice -b`, extracts the measurements and writes one row of the table (`inverter/corner_results.md`).

| Corner | Temp (°C) | t_pHL (ps) | t_pLH (ps) | t_pd (ps) | V_M (V) | NM_L (V) | NM_H (V) |
|--------|-----------|------------|------------|-----------|---------|----------|----------|
| ss | −40 | 45.0 | 42.3 | 43.6 | 0.610 | 0.529 | 0.506 |
| ss | 27 | 45.5 | 43.7 | 44.6 | 0.610 | 0.512 | 0.488 |
| ss | 125 | 47.2 | 44.1 | **45.7** | 0.614 | 0.487 | 0.454 |
| tt | −40 | 38.5 | 36.2 | 37.4 | 0.619 | 0.517 | 0.473 |
| tt | 27 | 38.5 | 36.9 | 37.7 | 0.617 | 0.497 | 0.459 |
| tt | 125 | 39.8 | 36.8 | 38.3 | 0.621 | 0.471 | 0.424 |
| ff | −40 | 33.3 | 30.6 | 32.0 | 0.623 | 0.501 | 0.450 |
| ff | 27 | 33.3 | 31.0 | 32.1 | 0.621 | 0.480 | 0.436 |
| ff | 125 | 34.5 | 30.6 | 32.6 | 0.626 | 0.455 | **0.397** |

![Corner sweep output](docs/images/inverter_10_corner_sweep.png)

**Findings:**
- **Worst-case delay is 45.7 ps (ss, 125 °C)**, about 21 % slower than typical. The process corner dominates: t_pd spans 32.0 ps (ff) to 45.7 ps (ss).
- **Temperature has only a small effect** (tt: 37.4 to 38.3 ps from −40 to 125 °C). At a 1.2 V supply, the two effects of heating (lower carrier mobility makes the transistors slower, lower threshold voltage makes them faster) largely cancel. The applied temperatures were checked in the ngspice logs (`Doing analysis at TEMP = ...`), so this is a real effect, not a script error.
- **V_M stays between 0.610 and 0.626 V** in all 9 cases, so the 2:1 sizing is robust, not only tuned for the typical corner.
- **Smallest noise margin is 0.397 V (NM_H, ff, 125 °C)**, still a third of the supply.
- The script's tt / 27 °C row matches the manual results exactly, which validates the automation.

### Layout

Hand-drawn in KLayout with the IHP SG13G2 PDK (`inverter/layout/inverter.gds`, top cell `inverter`).

![Inverter layout](docs/images/inverter_11_layout.png)

| Element | How it is built |
|---------|-----------------|
| Transistors | IHP PCells `nmos` (W 1 µm, L 0.13 µm) and `pmos` (W 2 µm, L 0.13 µm), same sizes as the schematic, gates aligned vertically |
| Input `in` | gate poly joined between the two gates, `via_stack` PCell (GatPoly to Metal1) as input contact, enlarged Metal1 pad |
| Output `out` | Metal1 bar joining the two drains (left source/drain columns) |
| Supplies | Metal1 rails: `vdd` on top (PMOS source), `vss` at the bottom (NMOS source) |
| Body ties | `ntap1` on the vdd rail (N-well to vdd, PMOS body), `ptap1` on the vss rail (substrate to vss, NMOS body) |
| N-well | one rectangle covering the PMOS and the N-well tap |
| Pins | Metal1 pins with labels `in`, `out`, `vdd`, `vss` (same names as the schematic, for LVS) |

**DRC:** clean, 0 errors with the IHP maximal rule set (KLayout DRC from the SG13G2 PDK menu).

The first DRC run found 6 violations, each fixed by reading the rule and the marker coordinates:

| Rule | Problem | Fix |
|------|---------|-----|
| M1.a (min Metal1 width 0.16 µm) | vdd connector only 0.15 µm wide | widened to 0.20 µm |
| M1.d (min Metal1 area 0.09 µm²) | input contact pad only 0.042 µm² | Metal1 pad enlarged to 0.32 × 0.30 µm |
| NW.a (min N-well width 0.62 µm) | tap well and PMOS well only touched at a corner, leaving narrow notches | one N-well rectangle covering both |
| NW.d (N-well to N+ active ≥ 0.31 µm) | merged N-well too close to the NMOS | N-well bottom edge set 0.34 µm above the NMOS active area |

![DRC clean](docs/images/inverter_12_drc_clean.png)


### LVS (layout versus schematic)

KLayout LVS with the IHP SG13G2 runset: **PASS, netlists match**
(4 pins, 6 nets, 4 devices: nmos W=1u, pmos W=2u, L=0.13u, ntap1, ptap1).

![LVS cross reference](docs/images/inverter_13_lvs_match.png)
![LVS pass](docs/images/inverter_14_lvs_pass.png)

Lessons from the first runs:

| Problem | Cause | Fix |
|---|---|---|
| `.subckt` commented out (`**.subckt`) | Xschem top level not written as a subcircuit | Removed the `**` with `sed` |
| All nets mismatched | Taps are extracted as devices (ntap1, ptap1) between the rail and the body net | Added both taps to the LVS netlist |
| Transistors missing in the reference | `XM` lines are read as subcircuit calls | Used `M` (MOS) lines |

The reference netlist is `inverter/layout/inverter_lvs.spice`.


### Post-layout simulation

Parasitic extraction with Magic (`inverter/layout/pex.tcl`): drain/source areas and
6 wiring capacitances (about 0.5 fF on `out`). The extracted netlist replaces the
schematic inverter in the same testbench (tt, 27 C, 10 fF load).

| Measurement | Schematic | Post-layout | Change |
|---|---|---|---|
| tpHL | 38.5 ps | 39.4 ps | +0.9 ps |
| tpLH | 36.9 ps | 37.8 ps | +0.9 ps |
| tpd | 37.7 ps | 38.6 ps | +0.9 ps (+2.4 %) |
| trise | 44.1 ps | 45.6 ps | +1.5 ps |
| tfall | 39.1 ps | 40.5 ps | +1.4 ps |

The 10 fF load dominates, so the layout adds only about 2 %. With a small load
(one gate input, 1 to 2 fF) the parasitics would matter much more.

![Post-layout delay](docs/images/inverter_15_post_layout_delay.png)

### Files

| File | Content |
|------|---------|
| `inverter/inverter.sch` | transistor-level schematic |
| `inverter/inverter.sym` | symbol (block view) |
| `inverter/inverter_tb.sch` | transient testbench with simulation commands and delay measurements |
| `inverter/inverter_dc_tb.sch` | DC sweep testbench: transfer curve, threshold, noise margins |
| `inverter/corners.sh` | corner sweep script (ss/tt/ff at −40/27/125 °C) |
| `inverter/corner_results.md` | corner sweep results table, generated by the script |
| `inverter/layout/inverter.gds` | layout (DRC clean, LVS clean) |
| `inverter/layout/inverter_lvs.spice` | reference netlist for LVS (transistors and taps) |
| `inverter/layout/pex.tcl` | Magic script for parasitic extraction |
| `inverter/layout/inverter_pex.spice` | extracted netlist with parasitic capacitances |
| `inverter/layout/inverter_pex_sub.spice` | extracted netlist wrapped as subcircuit for the testbench |

### Inverter status
Complete: schematic, simulation, corners, layout, DRC, LVS and post-layout
simulation. The optional ring oscillator and buffer chain were skipped in favour of
the ADC blocks.

## Step 1: Python system model

Behavioural model of the 8-bit SAR ADC in `model/` (numpy, scipy, matplotlib).
Before any transistor design, the full converter is modelled and the block specs
are derived from an error budget.

### Ideal model

`model/sar_adc.py`: binary capacitor DAC (128, 64, ..., 1 unit caps + 1 dummy = 256)
and an 8-step binary search. Error parameters (cap mismatch, comparator offset and
noise, sampling noise) are part of the interface and set to zero here.

Ramp test (`model/ramp_test.py`): all 256 codes, monotonic, 1 LSB = 4.688 mV at
vref = 1.2 V.

![Ideal staircase](docs/images/model_01_ideal_staircase.png)

### Metrics

`model/metrics.py`: FFT test with a coherent sine (4096 points, 127 cycles) for
SNDR, SFDR and ENOB, and a ramp histogram test (64 hits per code) for DNL and INL.
The same functions will grade the transistor-level simulation and the hardware
test bench.

Ideal model (`model/metrics_test.py`):

| Metric | Result | Theory |
|---|---|---|
| SNDR | 49.97 dB | 49.92 dB |
| SFDR | 67.6 dB | |
| ENOB | 8.01 bit | 8.00 bit |
| DNL / INL | 0.000 / 0.000 LSB | 0 / 0 |
| Missing codes | 0 | 0 |

![FFT ideal](docs/images/model_02_fft_ideal.png)
![DNL INL ideal](docs/images/model_03_dnl_inl_ideal.png)

### Error sweeps

`model/error_sweep.py` adds one error at a time (seeded, reproducible):

| Error | Result |
|---|---|
| Sampling noise (kT/C) | ENOB 7.47 at 0.3 LSB rms; 0.3 LSB needs only about 2 fF |
| Comparator noise | Same effect as sampling noise |
| Comparator offset | No ENOB loss up to 6 LSB (28 mV), then the signal clips |
| Unit cap mismatch | DNL 95 % < 0.5 LSB needs sigma_u below about 1.5 % |

Capacitor mismatch, not kT/C noise, sets the unit capacitor size at 8 bit.

![Noise sweep](docs/images/model_04_noise_sweep.png)
![Offset sweep](docs/images/model_05_offset_sweep.png)
![Mismatch sweep](docs/images/model_06_mismatch_sweep.png)
![Mismatch example](docs/images/model_07_dnl_inl_mismatch_example.png)


### Error budget and block specs

`model/budget.py` splits the allowed ENOB loss (8.0 to 7.5 bit) into 50 % thermal
noise, 30 % capacitor mismatch and 20 % margin, sizes the unit capacitor from IHP
SG13G2 MIM data (1.5 fF/um2, 0.04 fF/um perimeter; matching coefficient assumed
1 %um, covered by a factor 3 margin) and derives the timing for 1 MS/s.

| Block | Spec |
|---|---|
| Unit capacitor | MIM 2.0 x 2.0 um, Cu = 6.3 fF, sigma about 0.5 % |
| DAC total | 256 Cu = 1.62 pF, kT/C noise 51 uV rms (0.01 LSB) |
| Comparator noise | <= 0.96 mV rms (0.20 LSB) |
| Comparator offset | <= 14 mV (3 sigma) |
| Timing | 250 ns sampling + 9 x 83 ns cycles (about 12 MHz) |
| Per cycle | DAC settling 50 ns, comparator decision 33 ns |
| Switches | Sampling Ron <= 25 kOhm, MSB DAC switch Ron <= 10 kOhm |

Check with all errors at their limits (100 chips): ENOB median 7.63, worst 7.60
(100/100 above 7.5), |DNL| 0.17 LSB, |INL| 0.12 LSB (95 % of chips).

![Unit cap choice](docs/images/model_08_unit_cap_choice.png)
![Spec check](docs/images/model_09_spec_check.png)


## Step 2: SystemVerilog model and automatic tests

### Analog real-number model

`rtl/sar_analog_rnm.sv`: sample-and-hold, binary capacitor DAC and comparator in
SystemVerilog with `real` voltages (offset and noise as parameters), matching the
Python model. `rtl/tb_analog.sv` drives it with a hand-written binary search:
0.3 / 0.6 / 0.75 / 0.9 V give codes 64 / 128 / 160 / 192, all as expected
(Icarus Verilog, `iverilog -g2012`).

### SAR logic

`rtl/sar_logic.v`: synthesizable Verilog-2005 state machine
(IDLE, SAMPLE 3 cycles, CONVERT 8 cycles, OUTPUT). With `start` held high it runs
back to back: 12 cycles at 12 MHz = 1 us per sample = 1 MS/s, as in the timing budget.

`rtl/tb_sar_logic.sv` tests all 256 codes with an ideal digital comparator:
0 errors, one result every 12 clock cycles (1.00 MS/s).
Verilator lint (`-Wall`): clean. Yosys synthesis: 187 generic cells.

### Complete ADC (top level)

`rtl/sar_adc_top.sv` connects the SAR logic and the analog real-number model; the
comparator decides on the falling clock edge. `rtl/tb_sar_adc_top.sv` runs the ADC
continuously at 1 MS/s with a slow ramp (16384 conversions, 64 per code):
all 256 codes, 0 wrong codes, 0 non-monotonic steps, exactly 64 hits per code.

Waveform (GTKWave, first 4 conversions at 0 V input): 3 sampling cycles, then the
binary search 0x80, 0x40, ... 0x01, a `done` pulse and the next conversion 1 us later.

![RTL waveform](docs/images/rtl_01_waveform.png)


### cocotb tests: RTL versus Python model

`tests/test_sar_adc.py` drives `sar_adc_top` from Python (cocotb 2.1, Icarus Verilog),
grades it with `model/metrics.py` and compares every code with the Python model.
Run with `python3 tests/test_sar_adc.py`.

| Test | Result |
|---|---|
| Sine, 4096 samples | SNDR 49.97 dB, ENOB 8.01 bit, 0 of 4096 codes differ from the model |
| Ramp, 16 hits per code | DNL 0.000, INL 0.000 LSB, no missing codes, 0 of 4352 codes differ |
| RTL rebuilt with 2 LSB comparator offset | Model with the same offset: 0 mismatches |

![RTL versus model](docs/images/rtl_02_cocotb_vs_model.png)

### Continuous integration

`.github/workflows/tests.yml` runs on every push (GitHub Actions, Ubuntu 24.04,
about 1 minute): Python system model checks, Verilator lint of the SAR logic, the
three SystemVerilog testbenches (each must print PASS) and the cocotb tests
(RTL versus Python model). The result plots are kept as a downloadable artifact.
The badge at the top of this page shows the current state.

### Step 2 summary

| Check | Result |
|---|---|
| Analog RNM (hand-driven binary search) | 6 of 6 voltages correct |
| SAR logic alone, all codes | 256 of 256, 12 cycles per sample = 1 MS/s, lint clean |
| Complete ADC, ramp | 16384 conversions, 0 wrong codes, monotonic |
| RTL versus Python model (cocotb) | 0 of 8448 codes differ, ENOB 8.01 bit |
| Offset build (2 LSB) | Model with the same offset: 0 mismatches |

## Step 3: Transistor-level blocks

### Comparator: StrongARM latch

`comparator/strongarm.spice` (version 2): 15 transistors in IHP SG13G2 (1.2 V):
clocked tail, input pair W 8u L 0.5u (sized for offset with the IHP mismatch model,
3.9 mV um / sqrt(WL)), cross-coupled latch W 4u L 0.26u, reset switches and the
warm-up inverter as output buffer. Simulated from Python (`comparator/spice.py`,
ngspice, runs in parallel on several cores).

| Device | Function | W / L |
|---|---|---|
| M0 | clocked tail | 4u / 0.13u |
| M1, M2 | input pair | 8u / 0.5u |
| M3, M4 / M5, M6 | latch nmos / pmos | 4u / 0.26u |
| M7 to M10 | reset pmos | 1u / 0.13u |
| M11 to M14 | output inverters | 1u / 2u, 0.13u |

#### Decision time

`comparator/tran_test.py` (tt, 27 C, 12 MHz clock, common mode 0.6 V), both
polarities, tight solver tolerances (reltol 1e-5):

| Input difference | outp wins at +vd | outn wins at -vd |
|---|---|---|
| 100 mV | 210 ps | 210 ps |
| 10 mV | 288 ps | 288 ps |
| 1 mV | 342 ps | 342 ps |
| 0.1 mV | 357 ps | 357 ps |
| 0.01 mV | 359 ps | 359 ps |

Spec 33 ns: met with a factor of about 90. Both polarities give identical times, so
the circuit has no systematic offset. Below about 0.1 mV the decision time stops
growing in simulation (version 1 still showed about 78 ps per decade); this is
treated as a simulator resolution limit. In silicon the comparator noise
(a few hundred uV) is larger than 0.1 mV, so the 0.1 mV row is the meaningful
worst case.

![Comparator waveforms](docs/images/comp_01_waveforms.png)
![Decision time](docs/images/comp_02_decision_time.png)

#### Corners and common mode

`comparator/corners_test.py`: 5 process corners (tt, ss, ff, sf, fs) at −40, 27 and
125 °C, input 1 mV / 10 uV, common mode 0.6 V.

| Corner | −40 °C | 27 °C | 125 °C |
|---|---|---|---|
| tt | 347 / 381 ps | 342 / 359 ps | 347 / 355 ps |
| ss | 487 / **626** ps | 476 / 541 ps | 461 / 485 ps |
| ff | 258 / 270 ps | 262 / 269 ps | 278 / 282 ps |
| sf | 355 / 384 ps | 347 / 362 ps | 350 / 357 ps |
| fs | 344 / 388 ps | 343 / 365 ps | 351 / 362 ps |

**Findings:**
- **Worst case is ss at −40 °C, 626 ps**, a factor 53 below the 33 ns spec.
- **Cold is the slow side here**, the opposite of the inverter: the threshold voltage
  rises at low temperature while the input pair only sees about 0.6 V on its gates,
  so it conducts less.
- sf and fs are close to tt: the decision speed is set mainly by the NMOS devices
  (tail, input pair, latch).
- **Common mode:** flat from 0.6 to 1.0 V (291 to 342 ps), slower below 0.5 V
  (715 ps at 0.4 V) because of the NMOS input pair. The ADC works at 0.6 V.

![Comparator corners](docs/images/comp_03_corners.png)

#### Offset (Monte Carlo)

`comparator/offset_mc.py` uses the IHP mismatch models (`mos_tt_mismatch`, every
transistor gets a random threshold shift of 3.9 mV um / sqrt(WL)). Each run is one
virtual chip with a fixed seed; a slow differential ramp from −25 to +25 mV
(0.1 mV per clock) finds the input where the comparator flips. 100 runs in
parallel on 4 cores.

| Version | Latch nmos / pmos | Offset sigma | Of spec (4.7 mV) | Worst of 100 |
|---|---|---|---|---|
| v1 (`strongarm_v1.spice`) | 2u / 0.13u | 4.61 mV | 98 % | 12.3 mV |
| **v2 (`strongarm.spice`)** | **4u / 0.26u** | **3.55 mV** | **76 %** | **9.8 mV** |

v1 passed with only 2 % margin. The input pair alone gives 2.76 mV (Pelgrom), so
about sqrt(4.61² − 2.76²) = 3.7 mV came from the small latch transistors. Four
times the latch area halves that part, as measured in v2. Cost: decision time at
1 mV from 324 ps (v1) to 342 ps (v2).

Measurement lesson: with a ramp starting at −15 mV, one run decided at the very
first clock (still settling from power-up) and was recorded as −14.9 mV. Starting
the ramp at −25 mV, and flagging first-clock decisions as out of range, removed
this artifact (same seed, now 9.8 mV worst case).

![Offset Monte Carlo v1](docs/images/comp_04_offset_mc_v1.png)
![Offset Monte Carlo v2](docs/images/comp_04_offset_mc_v2.png)


#### Noise

`comparator/noise_test.py`: ngspice has no transistor noise in transient
simulations, so the thermal noise of the two input transistors (the dominant
contributor) is added as a source in series with each gate: density
4kT gamma / gm with gm = 1.78 mS from a DC operating point of the IHP device
(8u / 0.5u, 321 uA), gamma = 1. Measured like on silicon: for each input from
−1.5 to +1.5 mV the comparator decides 200 times, and the fraction of outp = 1
follows a Gaussian step whose width is the input-referred noise.

| Input | outp = 1 |
|---|---|
| −0.75 mV | 1.5 % |
| −0.25 mV | 24 % |
| 0 mV | 55.5 % |
| +0.25 mV | 78 % |
| +0.75 mV | 99.5 % |

**Input-referred noise: sigma 0.31 mV rms** (spec 0.96 mV, 32 %), centre −0.02 mV.
This is 0.07 LSB, and 3 times larger than the 0.1 mV where the simulated decision
time stops growing, so that plateau has no effect in practice.

![Comparator noise](docs/images/comp_05_noise.png)

#### Comparator summary

| Spec | Required | Achieved | Of spec |
|---|---|---|---|
| Decision time | ≤ 33 ns | 342 ps (worst corner 626 ps) | 2 % |
| Offset sigma | ≤ 4.7 mV | 3.55 mV | 76 % |
| Noise sigma | ≤ 0.96 mV | 0.31 mV | 32 % |

Note: the comparator was changed in Step 4 (version 3, input pair 2u / 0.13u)
after the complete ADC showed kickback; see "Comparator version 3" in Step 4.
The tables above describe version 2 (`comparator/strongarm_v2.spice`).


#### Schematic

`comparator/strongarm.sch` (Xschem, IHP `sg13_lv_nmos` / `sg13_lv_pmos`
symbols, nets connected by labels, pins clk, inp, inn, outp, outn, vdd, vss).
Body and source are joined with a short wire where they share a net.

![Comparator schematic](docs/images/comp_06_schematic.png)

The drawing is checked against the simulated netlist: Xschem writes its
netlist from the terminal (`xschem -x -n -s -q -o comparator/simulations
comparator/strongarm.sch`), and `comparator/compare_netlists.py` compares every
transistor (model, drain, gate, source, body, W, L, ng, m): **15 of 15 match**.


### Sampling switch

The switch connects the input to the DAC capacitance (1.62 pF) for 250 ns, then
holds. Its on-resistance must stay low for every input from 0 to 1.2 V
(spec 25 kOhm).

#### Plain switches first

`sampler/switch_test.py` (tt, 27 C): Ron versus input, and a track-and-hold of a
479.5 kHz sine (near Nyquist), 1024 samples at 1 MS/s, graded with
`model/metrics.py`.

| Switch | Ron at 0 / 0.6 / 1.0 V | Held range | SNDR | ENOB |
|---|---|---|---|---|
| NMOS 4u / 0.13u | 0.16 k / 1.95 k / 90 MOhm | 0 to 0.825 V | 12.2 dB | 1.73 bit |
| Transmission gate (NMOS 4u + PMOS 8u) | 0.16 k / 1.07 k / 0.35 kOhm | 0 to 1.196 V | 55.6 dB | 8.94 bit |

The NMOS switch turns off above about 0.8 V (gate-source voltage below threshold)
and clips the sine. The transmission gate passes the full range, but its Ron
changes by a factor of 7 over the input, which distorts the sample (SFDR 57 dB):
less than 1 bit above the 8-bit resolution at the typical corner. Next step: a
bootstrapped switch with constant gate-source voltage.

![Switch on-resistance](docs/images/sw_01_ron.png)
![Sampled sine FFT](docs/images/sw_02_sampled_fft.png)

#### Bootstrapped switch (first version, v1)

`sampler/bootstrap_v1.spice`: 10 transistors and a boost capacitor (200 fF, ideal
for now). In hold, Cb is charged to vdd and the switch gate is pulled to vss
(through the M4a / M4b stack, because the gate reaches 2 x vdd in track). In track,
Cb sits between the input and the gate, so the gate follows the input at
vin + vdd and the gate-source voltage, and with it Ron, stays nearly constant.

`sampler/bootstrap_test.py` with v1 (tt, 27 C):

| vin | Gate minus input | Ron |
|---|---|---|
| 0 V | 1.096 V | 180 Ohm |
| 0.6 V | 1.077 V | 218 Ohm |
| 1.2 V | 1.054 V | 263 Ohm |

| Switch | Ron variation | SNDR | SFDR | ENOB |
|---|---|---|---|---|
| NMOS | clips above 0.8 V | 12.2 dB | 12.8 dB | 1.73 bit |
| Transmission gate | factor 7 | 55.6 dB | 57.1 dB | 8.94 bit |
| **Bootstrapped** | **factor 1.46** | **74.9 dB** | **75.9 dB** | **12.15 bit** |

The remaining rise of Ron with the input is the body effect of the main switch
(body at vss, source following the input). At the typical corner v1 looked
finished; the corner run below showed it was not.

#### Corners, leakage and overstress

`sampler/bootstrap_corners.py` runs the bootstrapped switch with the same sine in
5 process corners (tt, ss, ff, sf, fs) at −40, 27 and 125 °C. Each case is split
into 16 short runs of 64 samples (the sine phase continues from run to run),
because one long run with the IHP models can stop with "timestep too small" at the
switch gate; a failed run is repeated with other solver settings (240 runs, about
30 needed a retry, none lost). For every sample the script also records:

- **hold droop:** how far the held voltage moves between 10 ns and 700 ns after the
  switch opens (leakage), in LSB (4.69 mV);
- **oxide stress:** the largest gate-source or gate-drain voltage of every
  transistor, against the IHP process spec (thin oxide VGS ≤ 1.65 V, thick
  oxide VGS ≤ 3.3 V);
- **drain-source voltage:** the spec gives no limit, 1.32 V (vdd + 10 %) is used as
  a guideline for the thin-oxide devices.

The transistors are read from the netlist, so the same script grades every
version (`python3 sampler/bootstrap_corners.py bootstrap_v3b.spice`).

**v1 failed in two ways:**

| Corner | −40 °C | 27 °C | 125 °C |
|---|---|---|---|
| tt | 12.10 | 12.14 | 9.74 |
| ss | 12.46 | 12.38 | 11.76 |
| ff | 12.80 | 12.71 | **7.83** |
| sf | 12.32 | 12.42 | 10.95 |
| fs | 12.29 | 12.83 | 8.74 |

(ENOB of the held samples, v1.)

- **Leakage when hot.** In hold the switch is off, but at 125 °C a fast NMOS
  still leaks enough to move the held voltage during the 700 ns conversion.
- **Oxide overstress.** At the start of track the gate jumps to vin + vdd while
  the output still holds the previous sample, so the main switch saw 1.93 V
  gate-source, above the 1.65 V thin-oxide limit.

**v2** (`bootstrap_v2.spice`) added M6, which holds the gate of M5 on the bottom of
Cb during track (M5 oxide 1.73 V to 1.25 V), and made the main switch longer
(8u / 0.26u) to reduce leakage. The leakage got worse (ff 125 °C: 4.59 bit), and
the cold corners lost about 1 bit from the larger injected charge.

**Sizing the main switch.** `sampler/ms_sizing.py` simulates the main switch
alone (fast, no convergence trouble) for 20 sizes: leakage at 125 °C as a
worst-case droop, Ron at tt 27 °C and ss −40 °C, and the SNDR left by the
input-dependent delay Ron(vin) x C on the 479.5 kHz sine.

| Device | Example | Droop ff 125 °C | Ron (tt 27 °C) | Tracking SNDR |
|---|---|---|---|---|
| thin oxide `sg13_lv_nmos` | 1u / 0.13u | 0.62 LSB | 806 to 1133 Ohm | 65.6 dB |
| thin oxide `sg13_lv_nmos` | 4u / 0.13u (v1) | 3.36 LSB | 179 to 240 Ohm | 80.3 dB |
| thin oxide `sg13_lv_nmos` | 4u / 0.26u | 14.41 LSB | 263 to 329 Ohm | 81.4 dB |
| thick oxide `sg13_hv_nmos` | 16u / 0.45u | 0.07 LSB | 354 to 806 Ohm | 59.9 dB |

Two findings: in this PDK the thin-oxide leakage **rises** with channel length
(shortest L leaks least, probably from the halo implants), which explains v2; and
the thick-oxide device leaks about 100 times less, but its higher threshold makes
Ron change more with the input.

![Main switch sizing](docs/images/sw_06_ms_sizing.png)

**Two candidates through the full corner run:**

| Version | Main switch | Worst ENOB | Worst droop | Main switch oxide |
|---|---|---|---|---|
| v3a (`bootstrap_v3a.spice`) | thin oxide 1u / 0.13u, Cb 200 fF | 9.70 bit (ff 125 °C) | 0.24 LSB | **2.20 V, above 1.65 V** |
| **v3b (`bootstrap_v3b.spice`)** | **thick oxide 16u / 0.45u, Cb 400 fF** | **9.06 bit (ss −40 °C)** | **0.05 LSB** | **1.85 V, below 3.3 V** |

A smaller thin-oxide switch fixes the leakage but not the overstress, so **v3b is
the final design** (`sampler/bootstrap.spice` = v3b). The target was at least 9 bit
in every corner: an ideal 8-bit converter has 49.9 dB SNDR, and a sampler at about
56 dB or better costs it less than 0.2 bit.

ENOB of v3b:

| Corner | −40 °C | 27 °C | 125 °C |
|---|---|---|---|
| tt | 9.83 | 9.75 | 9.88 |
| ss | **9.06** | 9.37 | 9.25 |
| ff | 10.51 | 10.47 | 10.41 |
| sf | 9.54 | 9.59 | 9.47 |
| fs | 10.20 | 10.29 | 10.18 |

The slow corners are now the worst, because Ron is highest there; temperature
has almost no effect any more.

![Corner results v2](docs/images/sw_05_bootstrap_corners_v2.png)
![Corner results v3a](docs/images/sw_05_bootstrap_corners_v3a.png)
![Corner results v3b](docs/images/sw_05_bootstrap_corners_v3b.png)

Final switch at tt, 27 °C (`sampler/bootstrap_test.py`):

| vin | Gate minus input | Ron |
|---|---|---|
| 0.4 V | 1.070 V | 504 Ohm |
| 0.6 V | 1.063 V | 583 Ohm |
| 0.8 V | 1.055 V | 717 Ohm |
| 1.2 V | 1.041 V | 1102 Ohm |

Ron 367 to 1102 Ohm (factor 3.0, 23 times below the 25 kOhm spec). Track and hold:
SNDR 60.5 dB, SFDR 60.8 dB, **ENOB 9.75 bit** (transmission gate 8.94 bit).

![Bootstrap gate drive and Ron](docs/images/sw_03_bootstrap_ron.png)
![Bootstrap versus transmission gate](docs/images/sw_04_bootstrap_fft.png)

**Open points, documented on purpose:**
- The IHP spec states the 3.3 V thick-oxide limit for L ≥ 0.6 um. The main switch
  uses 0.45 um at 1.85 V gate stress and below 1.2 V drain-source; oxide strength
  depends on oxide thickness, so this is treated as safe. Fallback: L 0.6 um with
  a wider switch.
- M4a, M8 and M7 (thin oxide) reach 1.45 to 1.75 V drain-source for a moment at
  the clock edges. The spec gives no drain-source limit for these devices; their
  oxide stays below 1.65 V.
- The boost capacitor is still ideal; it becomes a MIM capacitor before layout.

Simulation lesson: parallel ngspice runs share one work folder, and every run
rewrote the `.spiceinit` file that loads the PSP models. A run that read it in the
middle of a rewrite started without models ("Unknown model type psp103va").
`comparator/spice.py` now writes the file only when it changes, in one step.

#### Schematic

`sampler/bootstrap.sch` (Xschem): the main switch with the IHP thick-oxide symbol
`sg13_hv_nmos`, all other transistors `sg13_lv_nmos` / `sg13_lv_pmos`, nets
connected by labels, ports clk, clkb, in, out, vdd, vss.

![Bootstrapped switch schematic](docs/images/sw_07_bootstrap_schematic.png)

Checked against the simulated netlist: Xschem writes its netlist from the terminal
(`xschem -x -n -s -q -o sampler/simulations sampler/bootstrap.sch`), and
`sampler/compare_netlists.py` compares every transistor (model, drain, gate, source,
body, W, L, ng, m) and the boost capacitor: **11 of 11 match**.

#### Sampling switch summary

| Spec | Required | Achieved (worst corner) |
|---|---|---|
| Ron | ≤ 25 kOhm | 1.1 kOhm (tt 27 °C) |
| ENOB of held samples, 479.5 kHz | ≥ 9 bit | 9.06 bit (ss −40 °C) |
| Hold droop, 700 ns, 125 °C | below 0.5 LSB | 0.05 LSB |
| Oxide stress | IHP spec limits | pass, all devices |
| Schematic | matches the netlist | 11 of 11 devices |

### Capacitor DAC

8-bit binary capacitor array: 256 IHP MIM unit capacitors in groups of 128, 64,
..., 1 plus one dummy, all top plates on one node. Each group's bottom plate is
switched to vref (1.2 V) or vss by an inverter driven by the inverted SAR bit.

#### Unit capacitor

`dac/unit_cap.py` measures the IHP `cap_cmim` (2 x 2 um) in ngspice (AC current
at 1 MHz):

| Check | Result | Budget (Step 1) |
|---|---|---|
| Value, typ 27 °C | 6.320 fF | 6.32 fF |
| −40 to 125 °C | 6.319 to 6.322 fF | |
| Capacitor corners | 5.72 / 6.32 / 6.92 fF (±10 %) | ratios unchanged |
| Mismatch, 200 Monte Carlo runs | sigma 0.511 % | 0.5 % (assumed) |

The IHP process spec gives no matching number, so the budget had to assume one.
The PDK mismatch model (1 % / sqrt(area in um2)) confirms it.

![Unit capacitor](docs/images/dac_01_unit_cap.png)

#### Bit switch

`dac/bit_switch.py` sizes the inverter for the hardest load, the MSB group
(128 units, 809 fF, top plate grounded as a conservative case): settling to
0.5 LSB (2.34 mV) within 50 ns, in 5 corners x 3 temperatures.

| NMOS / PMOS | Worst corner (ss 125 °C) fall / rise | Ron estimate |
|---|---|---|
| 0.15u / 0.3u | 31.0 ns / does not settle | |
| 0.3u / 0.6u | 23.8 / 25.2 ns | 5.0 kOhm |
| **0.5u / 1.0u** | **14.3 / 15.5 ns** | **3.1 kOhm** |
| 1u / 2u | 6.7 / 8.0 ns | 1.6 kOhm |

**0.5u / 1.0u** is the smallest size with a factor 3 margin to the 50 ns budget
(Ron spec 10 kOhm). Hot and slow is the worst case here: a fully switched-on
transistor is limited by carrier mobility, which drops with temperature.

![Bit switch](docs/images/dac_02_bit_switch.png)

#### Complete DAC

`dac/cdac.spice` (8 inverters, 9 capacitor groups) and `dac/cdac_test.py`: the top
plate is reset to 0 V, then the bits step through all 256 codes, one 83 ns SAR
cycle per code. Tight solver tolerance (reltol 1e-5), because one LSB is only
4.7 mV.

| Check | Result |
|---|---|
| Full scale | 1.1953 V (ideal vref x 255/256) |
| DNL / INL without mismatch | below 0.001 LSB |
| Settling error 50 ns after a code change, tt 27 °C | 0.0007 LSB |
| Same, worst corner (ss 125 °C, capacitors +10 %) | 0.0008 LSB |
| Superposition (8 single-bit steps rebuild all codes) | within 0.0014 LSB |

Mismatch Monte Carlo, 100 virtual chips, every one of the 256 unit capacitors with
its own random draw:

| | Median | 95 % | Worst | Spec |
|---|---|---|---|---|
| max \|DNL\| | 0.075 LSB | 0.125 LSB | 0.175 LSB | 0.5 LSB |
| max \|INL\| | 0.057 LSB | 0.101 LSB | 0.120 LSB | 1 LSB |

The Python system model predicted 0.17 / 0.12 LSB (95 %) with all errors at their
limits; the transistor-level DAC alone stays below that. Same-size switches for
every bit and switches scaled with the group gave the same result, so all bits use
the same 0.5u / 1.0u inverter.

![Capacitor DAC](docs/images/dac_03_cdac.png)

#### Schematic

`dac/cdac.sch` (Xschem): one bit drawn, then copied 7 times, nets connected by
labels. Checked with `sampler/compare_netlists.py dac/cdac.spice
dac/simulations/cdac.spice`: **25 of 25 devices match** (16 transistors,
9 capacitors).

![Capacitor DAC schematic](docs/images/dac_04_cdac_schematic.png)

#### Capacitor DAC summary

| Spec | Required | Achieved |
|---|---|---|
| Unit capacitor | 6.32 fF, sigma 0.5 % | 6.320 fF, sigma 0.51 % |
| MSB settling to 0.5 LSB | ≤ 50 ns | 15.5 ns (worst corner) |
| DNL (95 % of chips) | ≤ 0.5 LSB | 0.125 LSB |
| INL (95 % of chips) | ≤ 1 LSB | 0.101 LSB |
| Schematic | matches the netlist | 25 of 25 devices |

## Step 4: Complete converter at transistor level

### Architecture: fully differential

A single-ended top-plate sampled SAR would push the top plate outside the supply.
The converter is therefore fully differential: two bootstrapped switches sample
vin+ and vin- onto two capacitor DACs, and the comparator compares the two top
plates. During sampling the DAC word is held at 0x80 (midscale); the P DAC is driven
by the bits, the N DAC by the inverted bits, so both top plates move by the same
amount in opposite directions: the common mode stays at 0.6 V and the top plates
stay inside 0 to 1.2 V. LSB = 2 x 1.2 V / 256 = 9.4 mV (differential).

`model/diff_sar.py` models exactly this charge redistribution. A differential
input vd gives the same codes as the single-ended model for (vd + 1.2) / 2:
**0 of 4177** ramp codes differ, so the Python and SystemVerilog models from
Steps 1 and 2 stay the reference. Parasitic capacitance on the top plates only
scales the input range (gain error), it adds no nonlinearity in the model.

![Differential model](docs/images/model_10_differential.png)

### SAR logic inside the analog simulation

ngspice 47 runs Verilog through Verilator (`vlnggen` script, `d_cosim` code model).
`top/sar_ctrl.v` wraps the unchanged `rtl/sar_logic.v` from Step 2 with a latch for
the comparator outputs, the midscale word while sampling and the P / N bit
drivers. With ideal analog parts (`top/cosim_check.py`) the Verilog in ngspice gives
the Python model's codes for 6 of 6 inputs.

### Block symbols and top level

Symbols for the switch and the DAC (Xschem), the main switch split into 2 fingers
of 8 um (IHP limit 10 um per finger; tt ENOB of the switch alone 9.90 bit).
`top/adc_core.spice` is the analog core: 2 x bootstrap, 2 x cdac, 1 x strongarm.
The top-level schematic `top/adc_core.sch` is checked block by block, pin by pin by
name, with `top/compare_top.py`: **5 of 5 blocks match**.

![Analog core schematic](docs/images/adc_06_core_schematic.png)

### First conversions

`top/adc_first.py`: the real blocks with the Verilog logic. The two top plates
start apart after sampling and meet at 0.6 V after 8 decisions.

![First conversion](docs/images/adc_01_first_conversion.png)

### Finding and fixing a DNL problem: comparator version 3

The first full ramp (`top/adc_tests.py`, comparator version 2) gave **DNL 0.69 LSB
at code 127** (spec 0.5), and 0.30 at 63 / 191, 0.17 at 31 / 95 / 223, with no
mismatch in the simulation. The pattern halves with the bit weight: every decision
after a large DAC step was shifted. `top/dnl_debug.py` replaced one block at a time:

| Version | Hits at code 127 (8 = normal) |
|---|---|
| all real blocks | 13 |
| ideal comparator | 8 |
| ideal sampling switches | 13 |

So the comparator caused it: its large input pair (8u / 0.5u, sized for offset in
Step 3) sits on the floating top plates and kicks charge onto them. A sweep of the
input pair size:

| Input pair | Code 127 | Gate area |
|---|---|---|
| 8u / 0.5u (v2) | 13 | 4 um2 |
| 4u / 0.26u | 9 | 1.04 um2 |
| 2u / 0.26u | 9 | 0.52 um2 |
| **2u / 0.13u (v3)** | **8** | **0.26 um2** |

In the differential converter the comparator offset only shifts all codes together
(offset error, no DNL) and the LSB is twice as large, so the offset can be traded
for less kickback. Comparator version 3 (`comparator/strongarm.spice`, v2 kept as
`strongarm_v2.spice`), re-checked with the Step 3 scripts:

| | v2 | v3 |
|---|---|---|
| Decision time, 1 mV, tt | 342 ps | 906 ps |
| Worst corner (budget 33 ns) | 626 ps | 3.4 ns (ss, -40 °C, 10 uV) |
| Offset sigma (100 runs) | 3.55 mV | 9.9 mV |
| Noise sigma | 0.31 mV | 0.25 mV |
| Top-plate parasitic in the ADC | 61 fF | 10.6 fF |
| ADC DNL (code 127) | 0.69 LSB | 0.12 LSB |

Two lessons: the noise test needed a slower clock (100 MHz instead of 500 MHz),
because v3 takes up to 1.6 ns for tiny inputs and unfinished decisions faked a
0.5 mV offset; and v3 is sensitive to the input common mode (11 ns at 0.4 V,
0.9 ns at 0.6 V: in this PDK the shortest devices have the highest threshold), which
the differential scheme keeps fixed at 0.6 V. The offset sigma of 9.9 mV is 105 % of
the single-ended spec rescaled to the differential LSB (6 LSB rule from Step 1);
accepted, because offset adds no DNL, no ENOB loss, and the -1 dBFS test level leaves
about 130 mV headroom.

![Offset v3](docs/images/comp_04_offset_mc_v3.png)
![DNL with comparator v2](docs/images/adc_03_dnl_inl_cmp_v2.png)

### Results at transistor level (tt, 27 °C, comparator v3)

`top/adc_tests.py`, split into segments of 64 conversions on 8 cores, 0 retries:

| Test | Result | Spec |
|---|---|---|
| Sine 479.5 kHz, -1 dBFS, 1024 samples | **ENOB 7.86 bit**, SNDR 49.08 dB, SFDR 64.2 dB | ENOB ≥ 7.5 |
| Ideal 8-bit converter, same input | ENOB 7.86 bit | |
| Ramp, 8 conversions per code | **max \|DNL\| 0.12 LSB**, **max \|INL\| 0.10 LSB** | 0.5 / 1 LSB |
| Missing codes / monotonic | 0 / yes | |
| Gain error (top-plate parasitic 10.6 fF) | 0.7 % | |

With 8 conversions per code the histogram resolves 0.125 LSB, so the DNL is at
or below that resolution.

![Sine](docs/images/adc_02_sine.png)
![DNL and INL](docs/images/adc_03_dnl_inl.png)

### Correlation: transistor level, Python and SystemVerilog

`top/correlation.py` feeds both models exactly the inputs the transistor-level ADC
sampled (the SystemVerilog model through `rtl/tb_correlation.sv` and Icarus).
Two physical parameters are fitted: top-plate parasitic 11.0 fF (on the ramp) and
aperture delay 0.3 ns (on the sine).

| Test | Codes | Transistor vs models | Python vs SystemVerilog |
|---|---|---|---|
| Sine | 1024 | 14 differ, max 1 LSB | 0 differ |
| Ramp | 2049 | 24 differ, max 1 LSB | 0 differ |
| **Total** | **3073** | **98.8 % identical, rest 1 LSB** | **identical** |

![Correlation](docs/images/adc_04_correlation.png)

### Corners

`top/adc_corners.py`, same sine test:

| Corner | tt 27 | ss -40 | ss 125 | ff -40 | ff 125 | sf 27 | fs 27 |
|---|---|---|---|---|---|---|---|
| ENOB (bit) | 7.86 | 7.85 | 7.87 | 7.88 | 7.85 | 7.86 | 7.86 |

All corners stay at the ideal 8-bit value (7.86 bit at -1 dBFS); SFDR above 62 dB.

![Corners](docs/images/adc_05_corners.png)

### Power

`top/adc_power.py`, one supply per block, 64 conversions, tt 27 °C:

| Block | Power at 1 MS/s |
|---|---|
| DAC reference | 3.11 uW |
| Comparator | 1.21 uW |
| Sampling switches | 0.19 uW |
| SAR logic (estimate from 187 cells, not simulated) | 1.62 uW |
| **Total** | **6.1 uW** |

Walden figure of merit P / (2^ENOB x fs) = **26 fJ per conversion step**. The DAC
dominates, as expected for conventional switching.

### Step 4 summary

| Spec | Required | Achieved (transistor level) |
|---|---|---|
| Resolution / rate | 8 bit, 1 MS/s | 8 bit, 1 MS/s (12 MHz clock) |
| ENOB | ≥ 7.5 bit | 7.86 bit (all 7 corners 7.85 to 7.88) |
| DNL / INL | < 0.5 / < 1 LSB | 0.12 / 0.10 LSB |
| Missing codes | 0 | 0 |
| Model correlation | | 98.8 % of 3073 codes identical, rest 1 LSB |
| Power | | 6.1 uW, FoM 26 fJ/step |

Status: inverter complete; Python and SystemVerilog models with CI; all blocks at
transistor level with checked schematics; complete fully differential ADC simulated
at transistor level with the Verilog SAR logic in the loop, ENOB 7.86 bit in all
corners, DNL 0.12 / INL 0.10 LSB, 6.1 uW; next: layout (Step 5).