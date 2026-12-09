v {xschem version=3.4.8RC file_version=1.3}
G {}
K {}
V {}
S {}
F {}
E {}
N -220 -20 -170 -20 {lab=in}
N 130 -0 180 -0 {lab=out}
N 130 -20 260 -20 {lab=vdd}
N -220 -60 -220 -20 {lab=in}
N 130 -60 130 -20 {lab=vdd}
N 180 -60 180 -0 {lab=out}
C {inverter.sym} -20 0 0 0 {name=x1}
C {vsource.sym} 260 10 0 0 {name=V1 value=1.2 savecurrent=false}
C {vsource.sym} -220 10 0 0 {name=V2 value="pulse(0 1.2 0 50p 50p 1n 2n)" savecurrent=false}
C {capa.sym} 180 30 0 0 {name=C1
m=1
value=10f
footprint=1206
device="ceramic capacitor"}
C {gnd.sym} -220 40 0 0 {name=l1 lab=0}
C {lab_pin.sym} -220 -60 0 0 {name=p1 sig_type=std_logic lab=in}
C {lab_pin.sym} 130 -60 0 0 {name=p2 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 180 -60 0 0 {name=p3 sig_type=std_logic lab=out}
C {gnd.sym} 130 20 0 0 {name=l2 lab=0}
C {gnd.sym} 260 40 0 0 {name=l3 lab=0}
C {gnd.sym} 180 60 0 0 {name=l4 lab=0}
C {simulator_commands_shown.sym} -180 -320 0 0 {name=COMMANDS
simulator=ngspice
only_toplevel=false
value=".lib cornerMOSlv.lib mos_tt
.param temp=27
.control
save all
tran 1p 6n
meas tran tphl TRIG v(in) VAL=0.6 RISE=2 TARG v(out) VAL=0.6 FALL=2
meas tran tplh TRIG v(in) VAL=0.6 FALL=2 TARG v(out) VAL=0.6 RISE=2
meas tran trise TRIG v(out) VAL=0.12 RISE=2 TARG v(out) VAL=1.08 RISE=2
meas tran tfall TRIG v(out) VAL=1.08 FALL=2 TARG v(out) VAL=0.12 FALL=2
let tpd = (tphl + tplh) / 2
print tpd
write inverter_tb.raw
.endc"}
