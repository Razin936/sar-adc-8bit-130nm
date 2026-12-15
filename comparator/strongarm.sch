v {xschem version=3.4.8RC file_version=1.3}
G {}
K {}
V {}
S {}
F {}
E {}
N -90 50 -60 50 {lab=vss}
N -60 20 -60 50 {lab=vss}
N -90 20 -60 20 {lab=vss}
N 650 -180 690 -180 {lab=vss}
N 690 -210 690 -180 {lab=vss}
N 650 -210 690 -210 {lab=vss}
N 890 -170 930 -170 {lab=vss}
N 930 -200 930 -170 {lab=vss}
N 890 -200 930 -200 {lab=vss}
N -180 -330 -150 -330 {lab=vdd}
N 30 -330 70 -330 {lab=vdd}
N -350 -330 -300 -330 {lab=vdd}
N 200 -330 250 -330 {lab=vdd}
N -500 -340 -460 -340 {lab=vdd}
N 380 -330 430 -330 {lab=vdd}
N 640 -330 690 -330 {lab=vdd}
N 880 -330 930 -330 {lab=vdd}
N -150 -360 -150 -330 {lab=vdd}
N -180 -360 -150 -360 {lab=vdd}
N -500 -370 -460 -370 {lab=vdd}
N -460 -370 -460 -340 {lab=vdd}
N -350 -360 -300 -360 {lab=vdd}
N -300 -360 -300 -330 {lab=vdd}
N 380 -360 430 -360 {lab=vdd}
N 430 -360 430 -330 {lab=vdd}
N 250 -360 250 -330 {lab=vdd}
N 200 -360 250 -360 {lab=vdd}
N 30 -360 70 -360 {lab=vdd}
N 70 -360 70 -330 {lab=vdd}
N 640 -360 690 -360 {lab=vdd}
N 690 -360 690 -330 {lab=vdd}
N 880 -360 930 -360 {lab=vdd}
N 930 -360 930 -330 {lab=vdd}
C {sg13g2_pr/sg13_lv_nmos.sym} -110 20 0 0 {name=M0
l=0.13u
w=4u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_nmos.sym} -340 -100 0 0 {name=M1
l=0.13u
w=2u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_nmos.sym} 180 -90 0 0 {name=M2
l=0.13u
w=2u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_nmos.sym} -350 -210 0 0 {name=M3
l=0.26u
w=4u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_nmos.sym} 180 -200 0 0 {name=M4
l=0.26u
w=4u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_nmos.sym} 630 -210 0 0 {name=M11
l=0.13u
w=1u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_nmos.sym} 870 -200 0 0 {name=M13
l=0.13u
w=1u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} -200 -330 0 0 {name=M5
l=0.26u
w=4u
ng=1
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} 10 -330 0 0 {name=M6
l=0.26u
w=4u
ng=1
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} -370 -330 0 0 {name=M7
l=0.13u
w=1u
ng=1
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} 180 -330 0 0 {name=M8
l=0.13u
w=1u
ng=1
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} -520 -340 0 0 {name=M9
l=0.13u
w=1u
ng=1
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} 360 -330 0 0 {name=M10
l=0.13u
w=1u
ng=1
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} 620 -330 0 0 {name=M12
l=0.13u
w=2u
ng=1
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} 860 -330 0 0 {name=M14
l=0.13u
w=2u
ng=1
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} -90 50 0 0 {name=p1 sig_type=std_logic lab=vss}
C {lab_pin.sym} 650 -180 0 0 {name=p2 sig_type=std_logic lab=vss}
C {lab_pin.sym} 890 -170 0 0 {name=p3 sig_type=std_logic lab=vss}
C {lab_pin.sym} -320 -100 0 0 {name=p4 sig_type=std_logic lab=vss}
C {lab_pin.sym} 200 -90 0 0 {name=p5 sig_type=std_logic lab=vss}
C {lab_pin.sym} 200 -200 0 0 {name=p6 sig_type=std_logic lab=vss}
C {lab_pin.sym} -330 -210 0 0 {name=p7 sig_type=std_logic lab=vss}
C {lab_pin.sym} -500 -370 0 0 {name=p8 sig_type=std_logic lab=vdd}
C {lab_pin.sym} -350 -360 0 0 {name=p9 sig_type=std_logic lab=vdd}
C {lab_pin.sym} -180 -360 0 0 {name=p10 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 30 -360 0 0 {name=p11 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 200 -360 0 0 {name=p12 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 380 -360 0 0 {name=p13 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 640 -360 0 0 {name=p14 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 880 -360 0 0 {name=p15 sig_type=std_logic lab=vdd}
C {lab_pin.sym} -130 20 0 0 {name=p16 sig_type=std_logic lab=clk}
C {lab_pin.sym} -390 -330 0 0 {name=p17 sig_type=std_logic lab=clk}
C {lab_pin.sym} 160 -330 0 0 {name=p18 sig_type=std_logic lab=clk}
C {lab_pin.sym} -540 -340 0 0 {name=p19 sig_type=std_logic lab=clk}
C {lab_pin.sym} 340 -330 0 0 {name=p20 sig_type=std_logic lab=clk}
C {lab_pin.sym} -90 -10 0 0 {name=p21 sig_type=std_logic lab=tail}
C {lab_pin.sym} -320 -70 0 0 {name=p22 sig_type=std_logic lab=tail}
C {lab_pin.sym} 200 -60 0 0 {name=p23 sig_type=std_logic lab=tail}
C {lab_pin.sym} -320 -130 0 0 {name=p24 sig_type=std_logic lab=p}
C {lab_pin.sym} -330 -180 0 0 {name=p25 sig_type=std_logic lab=p}
C {lab_pin.sym} -350 -300 0 0 {name=p26 sig_type=std_logic lab=p}
C {lab_pin.sym} 200 -120 0 0 {name=p27 sig_type=std_logic lab=q}
C {lab_pin.sym} 200 -170 0 0 {name=p28 sig_type=std_logic lab=q}
C {lab_pin.sym} 200 -300 0 0 {name=p29 sig_type=std_logic lab=q}
C {lab_pin.sym} -330 -240 0 0 {name=p30 sig_type=std_logic lab=x}
C {lab_pin.sym} -180 -300 0 0 {name=p31 sig_type=std_logic lab=x}
C {lab_pin.sym} -500 -310 0 0 {name=p32 sig_type=std_logic lab=x}
C {lab_pin.sym} 160 -200 0 0 {name=p33 sig_type=std_logic lab=x}
C {lab_pin.sym} -10 -330 0 0 {name=p34 sig_type=std_logic lab=x}
C {lab_pin.sym} 610 -210 0 0 {name=p35 sig_type=std_logic lab=x}
C {lab_pin.sym} 600 -330 0 0 {name=p36 sig_type=std_logic lab=x}
C {lab_pin.sym} 200 -230 0 0 {name=p37 sig_type=std_logic lab=y}
C {lab_pin.sym} 30 -300 0 0 {name=p38 sig_type=std_logic lab=y}
C {lab_pin.sym} 380 -300 0 0 {name=p39 sig_type=std_logic lab=y}
C {lab_pin.sym} -370 -210 0 0 {name=p40 sig_type=std_logic lab=y}
C {lab_pin.sym} -220 -330 0 0 {name=p41 sig_type=std_logic lab=y}
C {lab_pin.sym} 850 -200 0 0 {name=p42 sig_type=std_logic lab=y}
C {lab_pin.sym} 840 -330 0 0 {name=p43 sig_type=std_logic lab=y}
C {lab_pin.sym} 650 -240 0 0 {name=p44 sig_type=std_logic lab=outp}
C {lab_pin.sym} 640 -300 0 0 {name=p45 sig_type=std_logic lab=outp}
C {lab_pin.sym} 880 -300 0 0 {name=p46 sig_type=std_logic lab=outn}
C {lab_pin.sym} 890 -230 0 0 {name=p47 sig_type=std_logic lab=outn}
C {ipin.sym} -360 -100 0 0 {name=p48 lab=inp}
C {ipin.sym} 160 -90 0 0 {name=p49 lab=inn}
C {ipin.sym} -200 30 0 0 {name=p50 lab=clk}
C {opin.sym} 1060 -350 0 0 {name=p51 lab=outp}
C {opin.sym} 1070 -200 0 0 {name=p52 lab=outn}
C {iopin.sym} -670 -340 0 0 {name=p53 lab=vdd}
C {iopin.sym} -680 -160 0 0 {name=p54 lab=vss}
