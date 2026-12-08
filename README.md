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

Status: setup done, inverter warm-up next.