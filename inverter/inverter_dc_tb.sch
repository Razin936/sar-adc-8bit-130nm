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
C {vsource.sym} -220 10 0 0 {name=V2 value=0 savecurrent=false}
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
C {simulator_commands_shown.sym} -190 -340 0 0 {name=COMMANDS
simulator=ngspice
only_toplevel=false
value=".lib cornerMOSlv.lib mos_tt
.param temp=27
.control
save all
dc V2 0 1.2 1m
let gain = deriv(v(out))
meas dc vm when v(out)=v(in)
meas dc vil when gain=-1 cross=1
meas dc vih when gain=-1 cross=2
meas dc voh find v(out) when gain=-1 cross=1
meas dc vol find v(out) when gain=-1 cross=2
let nml = vil - vol
let nmh = voh - vih
print vm vil vih voh vol nml nmh
write inverter_dc_tb.raw
.endc"}
