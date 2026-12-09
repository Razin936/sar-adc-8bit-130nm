# 8-bit SAR ADC in 130 nm (IHP SG13G2)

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

The first circuit is a CMOS inverter: the smallest complete circuit, used to learn the full flow (schematic, symbol, testbench, simulation) before the ADC blocks. Inverters later reappear inside the ADC: in the comparator latch, the SAR logic, the capacitor DAC switches and the clock drivers.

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

### Files

| File | Content |
|------|---------|
| `inverter/inverter.sch` | transistor-level schematic |
| `inverter/inverter.sym` | symbol (block view) |
| `inverter/inverter_tb.sch` | transient testbench with simulation commands and delay measurements |
| `inverter/inverter_dc_tb.sch` | DC sweep testbench: transfer curve, threshold, noise margins |
| `inverter/corners.sh` | corner sweep script (ss/tt/ff at −40/27/125 °C) |
| `inverter/corner_results.md` | corner sweep results table, generated by the script |

### Next for the inverter
- Layout with DRC and LVS, post-layout delay
- Ring oscillator and buffer chain

Status: setup done, inverter schematic, transient simulation, delay measurement and DC sweep done, and verified in all process corners and temperatures (worst-case t_pd 45.7 ps at 10 fF, ss / 125 °C); layout next.