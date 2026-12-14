v {xschem version=3.4.8RC file_version=1.3}
G {}
K {}
V {}
S {}
F {}
E {}
C {sg13g2_pr/sg13_lv_nmos.sym} -40 0 0 0 {name=M1
l=0.13u
w=2u
 ng=1
 m=1
  mm_ok=1
 model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_nmos.sym} 180 0 0 0 {name=M6
l=0.13u
w=1u
 ng=1
 m=1
  mm_ok=1
 model=sg13_lv_nmos
spiceprefix=X}
C {sg13g2_pr/sg13_lv_nmos.sym} 160 -150 0 0 {name=M9
l=0.13u
w=1u
 ng=1
 m=1
  mm_ok=1
 model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_nmos.sym} 540 -310 0 0 {name=M4a
l=0.13u
w=1u
 ng=1
 m=1
  mm_ok=1
 model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_hv_nmos.sym} 540 -170 0 0 {name=M4b
l=0.13u
w=1u
 ng=1
 m=1
  mm_ok=1
 model=sg13_lv_nmos
spiceprefix=X}
C {sg13g2_pr/sg13_lv_nmos.sym} 750 -170 0 0 {name=M7
l=0.13u
w=2u
 ng=1
 m=1
  mm_ok=1
 model=sg13_lv_nmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} -50 -300 0 0 {name=M2
l=0.13u
w=2u
 ng=1
 m=1
  mm_ok=1
 model=sg13_lv_pmos
spiceprefix=X
}
C {sg13g2_pr/sg13_lv_pmos.sym} 160 -310 0 0 {name=M8
l=0.13u
w=1u
 ng=1
 m=1
  mm_ok=1
 model=sg13_lv_pmos
spiceprefix=X}
C {sg13g2_pr/sg13_lv_pmos.sym} 340 -310 0 0 {name=M5
l=0.13u
w=2u
 ng=1
 m=1
  mm_ok=1
 model=sg13_lv_pmos
spiceprefix=X}
C {capa.sym} -20 -150 0 0 {name=Cb
m=1
value=400f
footprint=1206
device="ceramic capacitor"}
C {sg13g2_pr/sg13_hv_nmos.sym} 960 -180 0 0 {name=MS
l=0.45u
w=16u
 ng=1
 m=1
  mm_ok=1
 model=sg13_hv_nmos
spiceprefix=X
}
C {lab_pin.sym} -20 30 0 0 {name=p5 sig_type=std_logic lab=vss}
C {lab_pin.sym} -60 0 0 0 {name=p6 sig_type=std_logic lab=clkb}
C {lab_pin.sym} -20 0 0 0 {name=p7 sig_type=std_logic lab=vss}
C {lab_pin.sym} -20 -30 0 0 {name=p8 sig_type=std_logic lab=bot
}
C {lab_pin.sym} 200 30 0 0 {name=p9 sig_type=std_logic lab=bot}
C {lab_pin.sym} 200 0 0 0 {name=p10 sig_type=std_logic lab=vss}
C {lab_pin.sym} 160 0 0 0 {name=p11 sig_type=std_logic lab=g}
C {lab_pin.sym} 200 -30 0 0 {name=p12 sig_type=std_logic lab=n}
C {lab_pin.sym} -70 -300 0 0 {name=p14 sig_type=std_logic lab=g}
C {lab_pin.sym} -30 -330 0 0 {name=p15 sig_type=std_logic lab=vdd}
C {lab_pin.sym} -30 -270 0 0 {name=p16 sig_type=std_logic lab=top}
C {lab_pin.sym} -30 -300 0 0 {name=p17 sig_type=std_logic lab=top}
C {lab_pin.sym} 560 -340 0 0 {name=p18 sig_type=std_logic lab=g}
C {lab_pin.sym} 560 -280 0 0 {name=p19 sig_type=std_logic lab=mid}
C {lab_pin.sym} 140 -310 0 0 {name=p20 sig_type=std_logic lab=clk}
C {lab_pin.sym} 520 -310 0 0 {name=p21 sig_type=std_logic lab=vdd
}
C {lab_pin.sym} 560 -310 0 0 {name=p22 sig_type=std_logic lab=vss}
C {lab_pin.sym} 560 -200 0 0 {name=p23 sig_type=std_logic lab=mid}
C {lab_pin.sym} 520 -170 0 0 {name=p24 sig_type=std_logic lab=clkb}
C {lab_pin.sym} 560 -140 0 0 {name=p25 sig_type=std_logic lab=vss}
C {lab_pin.sym} 560 -170 0 0 {name=p26 sig_type=std_logic lab=vss}
C {lab_pin.sym} 980 -150 0 0 {name=p27 sig_type=std_logic lab=out}
C {lab_pin.sym} 940 -180 0 0 {name=p3 sig_type=std_logic lab=g}
C {lab_pin.sym} 980 -180 0 0 {name=p2 sig_type=std_logic lab=vss}
C {lab_pin.sym} 980 -210 0 0 {name=p4 sig_type=std_logic lab=in}
C {lab_pin.sym} 360 -280 0 0 {name=p1 sig_type=std_logic lab=g}
C {lab_pin.sym} 320 -310 0 0 {name=p28 sig_type=std_logic lab=n}
C {lab_pin.sym} 360 -340 0 0 {name=p29 sig_type=std_logic lab=top}
C {lab_pin.sym} 360 -310 0 0 {name=p30 sig_type=std_logic lab=top}
C {lab_pin.sym} 180 -280 0 0 {name=p31 sig_type=std_logic lab=n}
C {lab_pin.sym} 180 -340 0 0 {name=p32 sig_type=std_logic lab=vdd
}
C {lab_pin.sym} 180 -310 0 0 {name=p33 sig_type=std_logic lab=vdd
}
C {lab_pin.sym} 180 -180 0 0 {name=p34 sig_type=std_logic lab=n}
C {lab_pin.sym} 140 -150 0 0 {name=p35 sig_type=std_logic lab=clk}
C {lab_pin.sym} 180 -120 0 0 {name=p36 sig_type=std_logic lab=bot
}
C {lab_pin.sym} 180 -150 0 0 {name=p37 sig_type=std_logic lab=vss}
C {lab_pin.sym} 770 -200 0 0 {name=p38 sig_type=std_logic lab=in}
C {lab_pin.sym} 730 -170 0 0 {name=p39 sig_type=std_logic lab=g}
C {lab_pin.sym} 770 -140 0 0 {name=p40 sig_type=std_logic lab=bot
}
C {lab_pin.sym} 770 -170 0 0 {name=p41 sig_type=std_logic lab=vss}
C {lab_pin.sym} -20 -120 0 0 {name=p42 sig_type=std_logic lab=bot
}
C {lab_pin.sym} -20 -180 0 0 {name=p43 sig_type=std_logic lab=top}
C {ipin.sym} 510 -60 0 0 {name=p13 lab=clk}
C {ipin.sym} 510 -30 0 0 {name=p44 lab=clkb}
C {ipin.sym} 510 0 0 0 {name=p45 lab=in}
C {opin.sym} 580 -60 0 0 {name=p46 lab=out}
C {iopin.sym} 580 -30 0 0 {name=p47 lab=vdd}
C {iopin.sym} 580 0 0 0 {name=p48 lab=vss}
