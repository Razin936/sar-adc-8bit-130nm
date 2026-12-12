gds read layout/inverter.gds
load inverter
select top cell
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice cthresh 0
ext2spice format ngspice
ext2spice -o layout/inverter_pex.spice
quit -noprompt
