v {xschem version=3.4.8RC file_version=1.3}
G {}
K {}
V {}
S {}
F {}
E {}
N -40 -60 -40 -40 {lab=out}
N -80 -60 -80 -10 {lab=in}
N -40 -100 -20 -100 {lab=vdd}
N -20 -130 -20 -100 {lab=vdd}
N -40 -130 -20 -130 {lab=vdd}
N -40 20 -20 20 {lab=vss}
N -20 -10 -20 20 {lab=vss}
N -40 -10 -20 -10 {lab=vss}
N -40 -150 -40 -130 {lab=vdd}
N -40 20 -40 50 {lab=vss}
N -120 -60 -80 -60 {lab=in}
N -80 -100 -80 -60 {lab=in}
N -40 -60 40 -60 {lab=out}
N -40 -70 -40 -60 {lab=out}
C {sg13g2_pr/sg13_lv_nmos.sym} -60 -10 0 0 {name=M1
l=0.13u
w=1u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} -60 -100 0 0 {name=M2
l=0.13u
w=2u
ng=1
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {ipin.sym} -120 -60 0 0 {name=p1 lab=in}
C {opin.sym} 40 -60 0 0 {name=p2 lab=out}
C {iopin.sym} -40 -150 0 0 {name=p3 lab=vdd}
C {iopin.sym} -40 50 0 0 {name=p4 lab=vss}
